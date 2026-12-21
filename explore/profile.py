import pandas as pd, numpy as np, json, pathlib

RAW = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw"
pd.set_option("display.width", 200)

def hdr(t): print("\n" + "=" * 70 + f"\n{t}\n" + "=" * 70)

orders = pd.read_csv(RAW / "orders.csv", dtype=str, keep_default_na=False)
customers = pd.read_csv(RAW / "customers.csv", dtype=str, keep_default_na=False)
exp = pd.read_csv(RAW / "experiment_assignment.csv", dtype=str, keep_default_na=False)
stores = pd.read_csv(RAW / "stores.csv", dtype=str, keep_default_na=False)
riders = pd.read_csv(RAW / "riders.csv", dtype=str, keep_default_na=False)

hdr("ORDERS SHAPE / DUPLICATES")
print("rows:", len(orders), "| unique order_id:", orders.order_id.nunique(),
      "| dup order_id rows:", len(orders) - orders.order_id.nunique())
print("fully duplicated rows:", orders.duplicated().sum())

hdr("CITY RAW VALUES")
print(orders.city.value_counts().to_string())
print("\ncustomers.city:"); print(customers.city.value_counts().to_string())

hdr("STATUS / SOURCE / TEST")
for c in ["status", "source_system", "is_test"]:
    print(f"\n{c}:"); print(orders[c].value_counts().to_string())

hdr("TIMESTAMP FORMATS")
fmt = np.where(orders.created_at.str.endswith("Z"), "iso_Z", "space_naive")
print(pd.Series(fmt).value_counts().to_string())
print("\nby source_system x format:")
print(pd.crosstab(orders.source_system, fmt).to_string())

dt = pd.to_datetime(orders.created_at.str.replace("Z", "", regex=False), format="mixed", errors="coerce")
print("\nunparseable:", dt.isna().sum())
print("min:", dt.min(), "| max:", dt.max())

hdr("MONEY COLUMNS")
for c in ["gmv", "discount", "delivery_fee"]:
    s = pd.to_numeric(orders[c], errors="coerce")
    print(f"{c}: nan={s.isna().sum()}, neg={ (s<0).sum() }, zero={(s==0).sum()}, "
          f"min={s.min()}, p50={s.median()}, max={s.max()}")
print("\npromo_code top:"); print(orders.promo_code.replace("", "<blank>").value_counts().head(10).to_string())

hdr("EXPERIMENT")
print("rows:", len(exp), "| unique cust:", exp.customer_id.nunique(),
      "| dupes:", len(exp) - exp.customer_id.nunique())
print(exp.experiment_group.value_counts().to_string())
print("assigned_at distinct:", exp.assigned_at.nunique(), exp.assigned_at.min(), exp.assigned_at.max())
print("exp customers not in customers.csv:", (~exp.customer_id.isin(customers.customer_id)).sum())
print("order customers not in exp:", (~orders.customer_id.isin(exp.customer_id)).sum())

hdr("DELIVERY FEE BY GROUP (all orders)")
o = orders.merge(exp, on="customer_id", how="left")
o["fee"] = pd.to_numeric(o.delivery_fee, errors="coerce")
print(o.groupby("experiment_group")["fee"].agg(["count", "mean", "median",
      lambda s: (s == 0).mean()]).rename(columns={"<lambda_0>": "pct_zero"}).to_string())

hdr("HOUR DISTRIBUTION BY SOURCE (naive clock hour)")
o["hour"] = dt.dt.hour
print(pd.crosstab(o.hour, o.source_system).to_string())

hdr("NIGHT VOLUME (hour in 0..3) BY WEEK")
o["date"] = dt.dt.date
o["week"] = dt.dt.to_period("W").astype(str)
night = o[o.hour.isin([0, 1, 2, 3])]
print("night rows total:", len(night))
print(night.groupby(["week"]).size().to_string())

hdr("REFERENCE TABLES")
print("stores:", len(stores), "| night_enabled True:", (stores.night_enabled == "True").sum())
print(stores.groupby(["city", "night_enabled"]).size().to_string())
print("\nriders:", len(riders), "| cities:", riders.city.nunique())

hdr("CROSS-TABLE CITY MISMATCHES")
m = o.merge(stores[["store_id", "city"]].rename(columns={"city": "store_city"}), on="store_id", how="left")
print("order.city != store.city (case-insensitive):",
      (m.city.str.lower() != m.store_city.str.lower()).sum())
print("orders with unknown store_id:", m.store_city.isna().sum())
