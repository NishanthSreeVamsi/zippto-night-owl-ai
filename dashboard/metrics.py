"""Metric definitions, kept apart from the page layout so they can be checked."""
import json
import math
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
LAUNCH_WEEK = 9
BANDS = ["00–04 (night)", "04–08", "08–12", "12–16", "16–20", "20–24"]


def load():
    orders = pd.read_parquet(DATA / "orders.parquet")
    users = pd.read_parquet(DATA / "users.parquet")
    constants = json.loads((DATA / "constants.json").read_text(encoding="utf-8"))
    orders["band"] = pd.Categorical.from_codes(orders.ist_hour // 4, BANDS, ordered=True)
    orders["cm_before_store"] = (orders.goods_margin + orders.delivery_fee
                                 - orders.rider_cost - orders.packaging_cost)
    orders["cm"] = orders.cm_before_store - orders.store_cost
    return orders, users, constants


def apply_filters(orders, cities=(), bands=(), weeks=(1, 16), groups=()):
    """An empty selection means "all"."""
    keep = orders.week.between(*weeks)
    if cities:
        keep &= orders.city.isin(cities)
    if bands:
        keep &= orders.band.isin(bands)
    if groups:
        keep &= orders.experiment_group.isin(groups)
    return orders[keep]


def kpis(df):
    n = len(df)
    if n == 0:
        return dict(orders=0, gmv=0.0, aov=None, cm=None, repeat=None, on_time=None)
    per_customer = df.customer_id.value_counts()
    return dict(
        orders=n,
        gmv=float(df.gmv.sum()),
        aov=float(df.gmv.mean()),
        cm=float(df.cm.mean()),
        repeat=float((per_customer >= 2).mean() * 100),
        on_time=float(df.on_time.mean() * 100),
    )


def by(df, column):
    """One row of KPIs for each value of a column."""
    rows = [{column: key, **kpis(part)} for key, part in df.groupby(column, observed=True)]
    return pd.DataFrame(rows)


def break_even(orders, weeks, cities, constants):
    """Night orders per store per night: actual against what covers the store cost."""
    since = max(weeks[0], LAUNCH_WEEK)
    night = apply_filters(orders, cities=cities, weeks=(since, weeks[1]))
    night = night[night.is_night & night.is_since_launch]
    if night.empty:
        return pd.DataFrame()
    nights = (weeks[1] - since + 1) * 7
    rows = []
    for city, part in night.groupby("city"):
        unit = part.cm_before_store.mean()
        store_nights = constants["night_stores_per_city"][city] * nights
        rows.append(dict(
            city=city,
            actual=len(part) / store_nights,
            needed=constants["store_cost_per_night"] / unit if unit > 0 else None,
            earned_before_store=unit,
        ))
    return pd.DataFrame(rows)


def experiment_users(orders, users, weeks, cities):
    """One row per assigned customer for the post-launch weeks selected."""
    since = max(weeks[0], LAUNCH_WEEK)
    post = apply_filters(orders, weeks=(since, weeks[1]))
    post = post[post.is_since_launch]
    night = post[post.is_night]
    u = users if not cities else users[users.city.isin(cities)]
    u = u.set_index("customer_id")
    stats = pd.DataFrame({
        "orders": post.groupby("customer_id").size(),
        "night_orders": night.groupby("customer_id").size(),
        "gmv": post.groupby("customer_id").gmv.sum(),
        "night_gmv": night.groupby("customer_id").gmv.sum(),
        "cm_before_store": post.groupby("customer_id").cm_before_store.sum(),
        "cm": post.groupby("customer_id").cm.sum(),
        "night_cm_before_store": night.groupby("customer_id").cm_before_store.sum(),
    })
    u = u.join(stats).fillna({c: 0 for c in stats.columns})
    u["day_orders"] = u.orders - u.night_orders
    u["night_converted"] = (u.night_orders > 0).astype(float)
    return u


def holm(pvalues):
    """Holm correction for testing several measures at once."""
    order = pvalues.sort_values().index
    adjusted, running = pd.Series(1.0, index=pvalues.index), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(order) - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def night_margin_bridge(u):
    """Split the change in night contribution per customer into two parts that add up."""
    t, c = u[u.experiment_group == "free_delivery"], u[u.experiment_group == "control"]
    nt, nc = t.night_orders.mean(), c.night_orders.mean()
    if not nt or not nc:
        return None
    mt = t.night_cm_before_store.mean() / nt
    mc = c.night_cm_before_store.mean() / nc
    return dict(lower_margin=(mt - mc) * nc, extra_orders=(nt - nc) * mt, total=nt * mt - nc * mc)


def effects(u):
    """Treatment minus control with 95% intervals, per assigned customer."""
    t, c = u[u.experiment_group == "free_delivery"], u[u.experiment_group == "control"]
    rows = []

    def add(label, mt, mc, se):
        diff = mt - mc
        rows.append(dict(
            metric=label, free_delivery=mt, control=mc, diff=diff,
            low=diff - 1.96 * se, high=diff + 1.96 * se,
            p=math.erfc(abs(diff / se) / math.sqrt(2)) if se > 0 else 1.0,
        ))

    for label, col in [("Night conversion", "night_converted"), ("Night orders", "night_orders"),
                       ("Day orders", "day_orders"), ("All orders", "orders"),
                       ("Night contribution before store cost", "night_cm_before_store"),
                       ("Total contribution before store cost (night + day)", "cm_before_store"),
                       ("Total contribution after store cost (night + day)", "cm")]:
        add(label, t[col].mean(), c[col].mean(),
            math.sqrt(t[col].var() / len(t) + c[col].var() / len(c)))

    # AOV is a ratio of two totals, so its error is calculated per customer.
    for label, num, den in [("Night AOV", "night_gmv", "night_orders"), ("AOV, all orders", "gmv", "orders")]:
        parts = []
        for arm in (t, c):
            ratio = arm[num].sum() / arm[den].sum()
            var = (arm[num] - ratio * arm[den]).var() / (len(arm) * arm[den].mean() ** 2)
            parts.append((ratio, var))
        add(label, parts[0][0], parts[1][0], math.sqrt(parts[0][1] + parts[1][1]))

    out = pd.DataFrame(rows)
    out["p_holm"] = holm(out.p)
    out["lift"] = out["diff"] / out.control.abs() * 100
    out["lift_low"] = out.low / out.control.abs() * 100
    out["lift_high"] = out.high / out.control.abs() * 100
    return out


def weekly_effect(orders, users, weeks, cities):
    rows = []
    for week in range(max(weeks[0], LAUNCH_WEEK), weeks[1] + 1):
        u = experiment_users(orders, users, (week, week), cities)
        row = effects(u).set_index("metric").loc["Night orders"]
        rows.append(dict(week=week - LAUNCH_WEEK + 1, free_delivery=row.free_delivery,
                         control=row.control, diff=row["diff"], low=row.low, high=row.high,
                         lift=row.lift))
    return pd.DataFrame(rows)
