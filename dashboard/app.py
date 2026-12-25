"""Zippto Night Owl dashboard: are late-night orders making or losing money?"""
import plotly.graph_objects as go
import streamlit as st

import metrics as m

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")

# Colour follows the entity everywhere: night/day, and the two experiment arms.
NIGHT, DAY = "#257de0", "#f47230"
FREE, CONTROL = "#00a888", "#8a8a8a"
LOSS, ZERO, GAIN = "#ec4647", "#e8e8e6", "#257de0"


@st.cache_data(show_spinner="Loading orders…")
def load():
    return m.load()


@st.cache_data(show_spinner="Comparing the two groups…")
def experiment(weeks, cities):
    orders, users, _ = load()
    u = m.experiment_users(orders, users, weeks, cities)
    return m.effects(u), m.weekly_effect(orders, users, weeks, cities), m.night_margin_bridge(u)


def rupees(x, digits=2):
    if x is None:
        return "–"
    return f"{'−' if x < 0 else ''}₹{abs(x):,.{digits}f}"


def pct(x):
    return "–" if x is None else f"{x:.2f}%"


def show(fig, height=340, legend=True):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=30, b=10), showlegend=legend,
                      legend=dict(orientation="h", y=1.12, x=0))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


orders, users, constants = load()

# ---------- filters ----------
with st.sidebar:
    st.header("Filters")
    cities = tuple(st.multiselect("City", sorted(orders.city.unique()), placeholder="All cities"))
    bands = tuple(st.multiselect("Hour band (IST)", m.BANDS, placeholder="All hours"))
    weeks = st.slider("Week (launch is week 9)", 1, 16, (m.LAUNCH_WEEK, 16))
    groups = tuple(st.multiselect("Experiment group", ["free_delivery", "control"],
                                  placeholder="All customers"))
    st.caption("Delivered orders only. Refunds, cancelled and test orders are excluded. "
               "Week 1 starts 3 Aug 2026; week 9 starts 28 Sep. "
               f"Data runs to {orders.ist_date.max():%d %b %Y}.")

df = m.apply_filters(orders, cities, bands, weeks, groups)

st.title("Zippto Night Owl")
st.caption("Are late-night (00:00–04:00 IST) orders making or losing money?")

if df.empty:
    st.warning("No orders match these filters. Clear a filter or widen the week range.")
    st.stop()

overview, unit, exp_tab, drill = st.tabs(["Overview", "Unit economics", "Experiment", "Drill-down"])
night, day = df[df.is_night], df[~df.is_night]

# ---------- overview ----------
with overview:
    since = m.apply_filters(orders, cities, (), (max(weeks[0], m.LAUNCH_WEEK), max(weeks[1], m.LAUNCH_WEEK)), groups)
    since = since[since.is_since_launch]
    n_cm = since[since.is_night].cm.mean()
    n_before = since[since.is_night].cm_before_store.mean()
    if weeks[1] < m.LAUNCH_WEEK:
        st.info("Night delivery starts in week 9. These weeks are before launch.")
    elif n_cm != n_cm:  # no night orders in this selection
        st.info("No night orders since launch in this selection.")
    elif n_cm < 0:
        st.error(f"**Night orders lose {rupees(-n_cm)} each since launch.** "
                 f"Before the night store cost they earn {rupees(n_before)}.")
    else:
        st.success(f"**Night orders earn {rupees(n_cm)} each since launch.**")

    st.caption("The line above uses the selected cities, groups and weeks from launch onwards. "
               "The hour band filter does not change it.")

    a, n, d = m.kpis(df), m.kpis(night), m.kpis(day)
    cards = [
        ("Orders", "orders", lambda v: f"{v:,}"),
        ("GMV", "gmv", lambda v: f"₹{v / 1e7:,.2f} cr" if v >= 1e7 else f"₹{v / 1e5:,.2f} L"),
        ("Average order value", "aov", rupees),
        ("Margin per order", "cm", rupees),
        ("Repeat rate", "repeat", pct),
        ("On time", "on_time", pct),
    ]
    helps = {"repeat": "Customers with 2 or more orders among the filtered orders. "
                       "A shorter week range or a single store gives a lower figure."}
    for row in (cards[:2], cards[2:4], cards[4:]):  # two per row so values are not cut off
        for col, (label, key, fmt) in zip(st.columns(2), row):
            with col.container(border=True):
                st.metric(label, fmt(a[key]), help=helps.get(key))
                st.caption(f"Night {fmt(n[key]) if len(night) else '–'} · "
                           f"Day {fmt(d[key]) if len(day) else '–'}")

    st.subheader("Week by week")
    options = {"Margin per order (₹)": "cm", "Margin before store cost (₹)": "cm_before_store",
               "Orders": "orders", "Average order value (₹)": "aov",
               "GMV (₹)": "gmv", "On time (%)": "on_time", "Repeat rate within the week (%)": "repeat"}
    choice = st.selectbox("Measure", list(options))
    trend = m.apply_filters(orders, cities, bands, (1, 16), groups)
    fig = go.Figure()
    for name, flag, colour in [("Night", True, NIGHT), ("Day", False, DAY)]:
        part = trend[trend.is_night == flag]
        if len(part):
            key = options[choice]
            w = (part.groupby("week", as_index=False)[key].mean() if key == "cm_before_store"
                 else m.by(part, "week"))
            fig.add_scatter(x=w.week, y=w[key], name=name, mode="lines+markers",
                            line=dict(color=colour, width=2), marker=dict(size=8))
    fig.add_vline(x=m.LAUNCH_WEEK - 0.5, line_dash="dot", line_color=CONTROL,
                  annotation_text="night launch")
    if options[choice].startswith("cm"):
        fig.add_hline(y=0, line_color=CONTROL)
    fig.update_layout(hovermode="x unified", xaxis_title="Week")
    show(fig)
    st.caption("The trend shows all 16 weeks; the week filter does not apply to this chart.")

# ---------- unit economics ----------
with unit:
    st.subheader("How one order makes or loses money")
    left, right = st.columns(2)
    for col, title, part in [(left, "Night order", night), (right, "Day order", day)]:
        with col:
            st.markdown(f"**{title}**")
            if part.empty:
                st.info("No orders in this selection.")
                continue
            steps = [part.goods_margin.mean(), part.delivery_fee.mean(), -part.rider_cost.mean(),
                     -part.packaging_cost.mean(), -part.store_cost.mean()]
            fig = go.Figure(go.Waterfall(
                x=["Goods margin", "Delivery fee", "Rider", "Packaging", "Night store", "Contribution"],
                y=steps + [0], measure=["relative"] * 5 + ["total"],
                text=[rupees(v) for v in steps + [part.cm.mean()]], textposition="outside",
                increasing=dict(marker_color=GAIN), decreasing=dict(marker_color=LOSS),
                totals=dict(marker_color=LOSS if part.cm.mean() < 0 else GAIN),
                hovertemplate="%{x}: %{text}<extra></extra>"))
            fig.update_yaxes(range=[min(0, part.cm.mean()) - 25, steps[0] + steps[1] + 30])
            show(fig, legend=False)

    st.subheader("Margin per order by city and hour band")
    grid = df.pivot_table(index="city", columns="band", values="cm", aggfunc="mean", observed=True)
    counts = df.pivot_table(index="city", columns="band", values="cm", aggfunc="size", observed=True)
    limit = float(grid.abs().max().max()) or 1.0
    fig = go.Figure(go.Heatmap(
        z=grid.values, x=list(grid.columns), y=list(grid.index), customdata=counts.values,
        zmin=-limit, zmax=limit, colorscale=[[0, LOSS], [0.5, ZERO], [1, GAIN]], xgap=2, ygap=2,
        text=[[("" if v != v else rupees(v, 1)) for v in row] for row in grid.values],
        texttemplate="%{text}",
        hovertemplate="%{y}, %{x}<br>Margin %{text}<br>%{customdata:,} orders<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    show(fig, legend=False)
    st.caption("Red loses money, blue earns it. Night store cost is charged to 00–04 orders since launch.")

    st.subheader("Night orders per store per night: actual against break-even")
    be = m.break_even(orders, weeks, cities, constants) if weeks[1] >= m.LAUNCH_WEEK else None
    if be is None or be.empty:
        st.info("Choose weeks from 9 onward to see break-even.")
    else:
        fig = go.Figure()
        fig.add_bar(y=be.city, x=be.actual, orientation="h", name="Actual", marker_color=NIGHT,
                    text=be.actual.round(1), textposition="inside")
        fig.add_scatter(y=be.city, x=be.needed, mode="markers", name="Needed to break even",
                        marker=dict(symbol="line-ns", size=28, color=LOSS,
                                    line=dict(width=4, color=LOSS)))
        for row in be.itertuples():
            gap = (row.needed / row.actual - 1) * 100
            fig.add_annotation(x=max(row.needed, row.actual), y=row.city, xanchor="left", xshift=10,
                               showarrow=False, text=f"needs +{gap:.0f}%" if gap > 0 else "covers cost")
        fig.update_xaxes(range=[0, float(max(be.needed.max(), be.actual.max())) * 1.2])
        fig.update_yaxes(autorange="reversed")
        show(fig, height=300)
        since = m.apply_filters(orders, cities, weeks=(max(weeks[0], m.LAUNCH_WEEK), weeks[1]))
        loss = since[since.is_night].groupby("city").cm.sum()
        losers = loss[loss < 0].sort_values()
        if len(losers) > 2:
            st.markdown(f"**{losers.index[0]} and {losers.index[1]} account for "
                        f"{losers.iloc[:2].sum() / losers.sum():.0%} of the night loss.**")
        st.dataframe(be.rename(columns={
            "city": "City", "actual": "Actual orders", "needed": "Break-even orders",
            "earned_before_store": "Earned per order before store cost (₹)"}).round(2),
            hide_index=True, width="stretch")
        st.caption("Ignores the hour band and experiment filters: a store's cost covers all its night orders.")

# ---------- experiment ----------
with exp_tab:
    st.subheader("Free night delivery against control")
    if weeks[1] < m.LAUNCH_WEEK:
        st.info("The experiment starts in week 9. Widen the week range.")
    else:
        table, weekly, bridge = experiment(weeks, cities)
        st.caption("Per assigned customer, including those with no orders. The ₹25 night fee was waived. "
                   "City and week filters apply; hour band and group filters do not.")

        st.markdown("**Change against control, with 95% interval**")
        fig = go.Figure(go.Scatter(
            x=table.lift, y=table.metric, mode="markers", marker=dict(size=11, color=FREE),
            error_x=dict(type="data", symmetric=False, array=table.lift_high - table.lift,
                         arrayminus=table.lift - table.lift_low, color=FREE, thickness=2),
            hovertemplate="%{y}: %{x:+.2f}%<extra></extra>"))
        fig.add_vline(x=0, line_color=CONTROL)
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(ticksuffix="%")
        show(fig, height=320, legend=False)
        st.dataframe(table[["metric", "free_delivery", "control", "diff", "low", "high", "p", "p_holm"]].rename(
            columns={"metric": "Measure", "diff": "Difference", "low": "95% low", "high": "95% high",
                     "p": "p-value", "p_holm": "p (Holm)"}).style.format(precision=4).format(
            lambda v: "<0.001" if v < 0.001 else f"{v:.3f}", subset=["p-value", "p (Holm)"]),
            hide_index=True, width="stretch")
        st.caption(f"p (Holm) corrects for testing {len(table)} measures at once; judge each result by it.")
        if bridge:
            st.info(f"**Night contribution per customer changed by {rupees(bridge['total'])}:** "
                    f"{rupees(bridge['lower_margin'])} from lower margin on the orders they would "
                    f"have placed anyway (the waived fee), and +{rupees(bridge['extra_orders'])} "
                    "from the extra orders.")

        st.markdown("**Extra night orders per customer, week by week since launch**")
        fig = go.Figure()
        fig.add_scatter(x=weekly.week, y=weekly.high, mode="lines", line=dict(width=0),
                        showlegend=False, hoverinfo="skip")
        fig.add_scatter(x=weekly.week, y=weekly.low, mode="lines", line=dict(width=0), fill="tonexty",
                        fillcolor="rgba(0,168,136,0.18)", name="95% interval", hoverinfo="skip")
        fig.add_scatter(x=weekly.week, y=weekly["diff"], mode="lines+markers", name="Difference",
                        line=dict(color=FREE, width=2), marker=dict(size=8), customdata=weekly.lift,
                        hovertemplate="Week %{x}: %{y:+.4f} (%{customdata:+.1f}%)<extra></extra>")
        fig.add_hline(y=0, line_color=CONTROL)
        fig.update_xaxes(title="Week since launch", dtick=1)
        show(fig)
        st.caption("When the band touches zero, that week's difference could be chance.")

# ---------- drill-down ----------
with drill:
    money = {c: st.column_config.NumberColumn(format="%.2f") for c in ["gmv", "aov", "cm", "repeat", "on_time"]}
    labels = {"orders": "Orders", "gmv": "GMV (₹)", "aov": "AOV (₹)", "cm": "Margin/order (₹)",
              "repeat": "Repeat %", "on_time": "On time %"}
    for key, label in labels.items():
        money[key] = st.column_config.NumberColumn(label, format="%d" if key == "orders" else "%.2f")
    money["city"] = st.column_config.Column("City")
    money["store_id"] = st.column_config.Column("Store")
    money["ist_date"] = st.column_config.DateColumn("Date", format="DD MMM YYYY")
    st.caption("Repeat rate counts customers with 2+ orders inside that row only, "
               "so it is lower for a store than for its city.")

    st.subheader("1. Cities")
    st.dataframe(m.by(df, "city").sort_values("cm"), hide_index=True, column_config=money, width="stretch")

    city = st.selectbox("City to open", sorted(df.city.unique()))
    in_city = df[df.city == city]
    st.subheader(f"2. Stores in {city}")
    st.dataframe(m.by(in_city, "store_id").sort_values("cm"), hide_index=True,
                 column_config=money, width="stretch")

    store = st.selectbox("Store to open", sorted(in_city.store_id.unique()))
    in_store = in_city[in_city.store_id == store]
    st.subheader(f"3. Days at {store}")
    st.dataframe(m.by(in_store, "ist_date").drop(columns="repeat"), hide_index=True,
                 column_config=money, width="stretch")

    date = st.selectbox("Date to open", sorted(in_store.ist_date.unique()),
                        format_func=lambda d: f"{d:%d %b %Y}")
    st.subheader("4. Orders")
    st.dataframe(in_store[in_store.ist_date == date][[
        "order_id", "ist_hour", "experiment_group", "gmv", "goods_margin", "delivery_fee",
        "rider_cost", "packaging_cost", "store_cost", "cm", "on_time"]].sort_values("ist_hour"),
        hide_index=True, width="stretch", column_config={
            "order_id": "Order", "ist_hour": "Hour", "experiment_group": "Group", "on_time": "On time",
            **{c: st.column_config.NumberColumn(label, format="%.2f") for c, label in [
                ("gmv", "GMV"), ("goods_margin", "Goods margin"), ("delivery_fee", "Delivery fee"),
                ("rider_cost", "Rider"), ("packaging_cost", "Packaging"),
                ("store_cost", "Night store"), ("cm", "Contribution")]}})
