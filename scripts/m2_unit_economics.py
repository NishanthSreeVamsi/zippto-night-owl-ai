"""Unit economics tables (M2) and the store figures used in the CFO memo.

Run after scripts/build.py and scripts/build_dashboard_data.py:
    python scripts/m2_unit_economics.py

Delivered orders since launch; refunds excluded. Night store cost is already
shared per order in dashboard/data/orders.parquet.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))

import metrics as m  # noqa: E402

orders, _, constants = m.load()
df = orders[orders.is_since_launch].copy()
df["net_revenue"] = df.goods_margin + df.delivery_fee
night = df[df.is_night]


def build_up(part):
    return {
        "orders": len(part), "gmv": part.gmv.mean(), "net_revenue": part.net_revenue.mean(),
        "rider": part.rider_cost.mean(), "packaging": part.packaging_cost.mean(),
        "before_store": part.cm_before_store.mean(), "store": part.store_cost.mean(),
        "margin": part.cm.mean(), "total_margin": part.cm.sum(),
    }


print("=== Build-up per order: night and day ===")
for label, part in [("night", night), ("day", df[~df.is_night])]:
    print(label, {k: round(float(v), 2) for k, v in build_up(part).items()})

print("\n=== Margin per order by city and hour band ===")
print(df.pivot_table(index="city", columns="band", values="cm", aggfunc="mean", observed=True).round(2).to_string())

print("\n=== Orders by city and hour band ===")
print(df.pivot_table(index="city", columns="band", values="cm", aggfunc="size", observed=True).to_string())

print("\n=== Night by city ===")
per_night = night.groupby(["city", "store_id", "ist_date"]).size().rename("orders").reset_index()
be = m.break_even(orders, (9, 16), (), constants).set_index("city")
for city, part in night.groupby("city"):
    needed = be.loc[city, "needed"]
    nights = per_night[per_night.city == city]
    print(f"{city:10s} orders {len(part):6,d}  per store-night {be.loc[city, 'actual']:.2f}  "
          f"break-even {needed:.2f}  store-nights above {int((nights.orders > needed).sum())}/{len(nights)}  "
          f"margin/order {part.cm.mean():.2f}  total {part.cm.sum():,.0f}")

print("\n=== Night total margin by store ===")
print(night.groupby(["city", "store_id"]).cm.sum().sort_values().round(0).to_string())

pool = night.store_cost.sum()
pre = night.cm_before_store.sum()
print(f"\nstore cost pool {pool:,.0f}   earned before store cost {pre:,.0f}   net {pre - pool:,.0f}")
closed = night[night.city.isin(["Hyderabad", "Gurugram"])]
print(f"closing Hyderabad + Gurugram night stores, if none of their orders moved elsewhere: "
      f"change {closed.store_cost.sum() - closed.cm_before_store.sum():+,.0f} over 8 weeks")
