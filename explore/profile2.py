import pandas as pd, numpy as np, pathlib, json

RAW = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw"
def hdr(t): print("\n" + "=" * 72 + f"\n{t}\n" + "=" * 72)

o = pd.read_csv(RAW / "orders.csv", dtype=str, keep_default_na=False)
exp = pd.read_csv(RAW / "experiment_assignment.csv", dtype=str, keep_default_na=False)
stores = pd.read_csv(RAW / "stores.csv", dtype=str, keep_default_na=False)
cost = json.loads((RAW / "cost_sheet.json").read_text())
rider = pd.read_csv(RAW / "cost_rider_by_hour.csv")
for c in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
    o[c] = pd.to_numeric(o[c], errors="coerce")

hdr("1. REFUND STRUCTURE - do refunded orders have BOTH a +row and a -row?")
ref = o[o.status == "REFUNDED"]
print("REFUNDED rows:", len(ref), "| of which gmv<0:", (ref.gmv < 0).sum(),
      "| gmv>0:", (ref.gmv > 0).sum())
pos_ids = set(o[o.gmv > 0].order_id)
print("negative-gmv order_ids that ALSO have a positive row:", ref[ref.gmv < 0].order_id.isin(pos_ids).sum())
print("negative-gmv rows with status DELIVERED:", ((o.gmv < 0) & (o.status == "DELIVERED")).sum())
print("\nnet gmv sum (all rows):", round(o.gmv.sum(), 2))
print("gmv sum if drop negative rows:", round(o[o.gmv > 0].gmv.sum(), 2))

hdr("2. DUPLICATE order_id - are they identical or conflicting?")
d = o[o.duplicated("order_id", keep=False)]
print("rows sharing an order_id:", len(d), "| distinct ids:", d.order_id.nunique())
g = d.groupby("order_id")
conf = g.agg(n=("order_id", "size"), nuniq_gmv=("gmv", "nunique"),
             nuniq_status=("status", "nunique"), nuniq_src=("source_system", "nunique"))
print("\nids where all fields identical:", (conf[["nuniq_gmv", "nuniq_status", "nuniq_src"]] == 1).all(axis=1).sum())
print("ids with conflicting gmv:", (conf.nuniq_gmv > 1).sum())
print("\nsample conflicting ids:")
print(d[d.order_id.isin(conf[conf.nuniq_gmv > 1].index[:3])]
      .sort_values("order_id")[["order_id", "created_at", "source_system", "status", "gmv"]].to_string(index=False))

hdr("3. CITY NORMALISATION -> residual order/store mismatch")
CMAP = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
        "mumbai": "Mumbai", "bombay": "Mumbai",
        "gurugram": "Gurugram", "gurgaon": "Gurugram",
        "hyderabad": "Hyderabad", "hyd": "Hyderabad"}
o["city_n"] = o.city.str.strip().str.lower().map(CMAP)
m = o.merge(stores[["store_id", "city", "night_enabled"]].rename(
    columns={"city": "store_city", "night_enabled": "night_store"}), on="store_id")
print("unmapped city:", o.city_n.isna().sum())
print("order.city != store.city after normalisation:", (m.city_n != m.store_city).sum())
print("cross-city pairs (order_city -> store_city):")
print(m[m.city_n != m.store_city].groupby(["city_n", "store_city"]).size().to_string())

hdr("4. TIMEZONE: night orders before launch, by source system")
o["is_utc"] = o.source_system == "legacy_pos"
base = pd.to_datetime(o.created_at.str.replace("Z", "", regex=False), format="mixed")
o["ist"] = np.where(o.is_utc, base + pd.Timedelta(hours=5, minutes=30), base)
o["ist"] = pd.to_datetime(o.ist)
o["hour_naive"] = base.dt.hour
o["hour_ist"] = o.ist.dt.hour
o["date_ist"] = o.ist.dt.date
launch = pd.Timestamp("2026-09-28")
o["pre_launch"] = o.ist < launch
night_n = o.hour_naive.isin([0, 1, 2, 3]); night_i = o.hour_ist.isin([0, 1, 2, 3])
print(pd.crosstab([o.pre_launch, o.source_system], night_n, margins=True,
                  rownames=["pre_launch", "source"], colnames=["naive_night"]).to_string())
print("\nIST-correct night rows: pre-launch", (o.pre_launch & night_i).sum(),
      "| post-launch", (~o.pre_launch & night_i).sum())
print("naive night rows:       pre-launch", (o.pre_launch & night_n).sum(),
      "| post-launch", (~o.pre_launch & night_n).sum())
print("\nnight orders by source, IST-correct, post-launch:")
print(o[~o.pre_launch & night_i].source_system.value_counts().to_string())

hdr("5. DELIVERY FEE = 0 BY HOUR BAND x GROUP (is the waiver night-only?)")
o2 = o.merge(exp, on="customer_id", how="left")
o2["band"] = pd.cut(o2.hour_ist, [-1, 3, 5, 11, 16, 21, 23],
                    labels=["00-03", "04-05", "06-11", "12-16", "17-21", "22-23"])
t = o2.groupby(["band", "experiment_group"], observed=True).delivery_fee.agg(
    n="size", pct_zero=lambda s: round((s == 0).mean() * 100, 1), mean="mean").unstack()
print(t.to_string())

hdr("6. DELIVERED vs PROMISED")
print("delivered_minutes missing:", o.delivered_minutes.isna().sum(),
      "| negative:", (o.delivered_minutes < 0).sum(),
      "| promised missing:", o.promised_minutes.isna().sum())
print("on-time rate (delivered<=promised):",
      round((o.delivered_minutes <= o.promised_minutes).mean() * 100, 1), "%")

hdr("7. MARGIN PREVIEW (TZ-fixed, DELIVERED, dedup, no tests, post-launch nights)")
w = o[(o.is_test == "False") & (o.status == "DELIVERED") & (o.gmv > 0)].drop_duplicates("order_id").copy()
w = w.merge(stores[["store_id", "night_enabled"]], on="store_id")
w = w.merge(rider, left_on="hour_ist", right_on="hour", how="left")
w["night"] = w.hour_ist.isin([0, 1, 2, 3]) & (w.night_enabled == "True") & (w.ist >= launch)
w["net_rev"] = 0.22 * (w.gmv - w.discount) + w.delivery_fee
w["store_alloc"] = 0.0
nights = w[w.night].copy()
cnt = nights.groupby(["store_id", "date_ist"]).order_id.transform("size")
nights["store_alloc"] = cost["night_store_cost_per_store_per_night_inr"] / cnt
w.loc[nights.index, "store_alloc"] = nights.store_alloc
w["cm"] = w.net_rev - w.rider_cost_per_order - cost["packaging_cost_per_order"] - w.store_alloc
w["band"] = pd.cut(w.hour_ist, [-1, 3, 5, 11, 16, 21, 23],
                   labels=["00-03", "04-05", "06-11", "12-16", "17-21", "22-23"])
print(w.groupby("band", observed=True).agg(
    orders=("order_id", "size"), gmv=("gmv", "mean"), net_rev=("net_rev", "mean"),
    rider=("rider_cost_per_order", "mean"), store=("store_alloc", "mean"),
    cm=("cm", "mean"), total_cm=("cm", "sum")).round(2).to_string())
print("\nCM per order: night(00-03, night stores, post-launch)", round(w[w.night].cm.mean(), 2),
      "| day", round(w[~w.night].cm.mean(), 2))
sn = nights.groupby(["store_id", "date_ist"]).size()
print("night orders per store-night: n=", len(sn), "mean=", round(sn.mean(), 1),
      "p10=", sn.quantile(.1), "p50=", sn.median(), "p90=", sn.quantile(.9))
print("break-even orders/store-night needed:",
      round(2300 / (w[w.night].net_rev.mean() - 58 - 7), 1))
