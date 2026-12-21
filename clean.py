"""Clean v1.1 dataset, build SQLite tables, run SQL answers, print audit.
Usage: python clean.py /path/to/extracted/dataset
Requires pandas>=2.0. SQLite is in the Python standard library.
"""
from pathlib import Path
import argparse, json, sqlite3
import pandas as pd

parser = argparse.ArgumentParser()
parser.add_argument("data", type=Path)
parser.add_argument("--output", type=Path, default=Path("output"))
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
raw = pd.read_csv(args.data / "orders.csv")
stores = pd.read_csv(args.data / "stores.csv")
assignment = pd.read_csv(args.data / "experiment_assignment.csv")
rider_cost = pd.read_csv(args.data / "cost_rider_by_hour.csv")
cost = json.loads((args.data / "cost_sheet.json").read_text())
assert stores.store_id.is_unique and assignment.customer_id.is_unique
assert rider_cost.hour.is_unique and len(rider_cost) == 24

# Count issues on raw rows. Source system agrees with the explicit UTC suffix.
utc = raw.created_at.str.endswith("Z")
assert utc.equals(raw.source_system.eq("legacy_pos"))
audit = {
    "raw_rows": len(raw),
    "raw_utc_rows": int(utc.sum()),
    "raw_test_rows": int(raw.is_test.sum()),
    "exact_duplicate_rows": int(raw.duplicated().sum()),
    "duplicate_order_rows": int(raw.order_id.duplicated().sum())
}
# Normalize using the authoritative store dimension before deduplicating.
canonical = stores.set_index("store_id").city
o = raw.assign(city=raw.store_id.map(canonical))
assert o.city.notna().all()
audit["raw_city_corrections"] = int(o.city.ne(raw.city).sum())
audit["distinct_city_corrections"] = int(o.loc[~raw.order_id.duplicated(),"city"].ne(raw.loc[~raw.order_id.duplicated(),"city"]).sum())
audit["distinct_utc_rows"] = int(utc.loc[~raw.order_id.duplicated()].sum())
o["placed_ist"] = pd.to_datetime(raw.created_at.str.removesuffix("Z"), format="mixed") + pd.to_timedelta(utc.astype(int) * 330, unit="min")
# Quantify why naïve UTC parsing changes the midnight window.
naive = pd.to_datetime(raw.created_at.str.removesuffix("Z"), format="mixed")
raw_switch=naive.dt.hour.lt(4).ne(o.placed_ist.dt.hour.lt(4))
audit["raw_night_band_changed_by_ist_conversion"] = int(raw_switch.sum())
audit["raw_utc_rows_crossing_calendar_date"] = int(naive.dt.date.ne(o.placed_ist.dt.date).sum())
o = o.drop(columns=["created_at", "source_system"])
# All duplicate IDs become identical after city and timestamp normalization.
assert not o.drop_duplicates().order_id.duplicated().any()
o = o.drop_duplicates("order_id")
audit["rows_after_dedup"] = len(o)
assert o.city.eq(o.store_id.map(canonical)).all() and o.placed_ist.notna().all()
audit["test_rows_after_dedup"] = int(o.is_test.sum())
o = o.loc[~o.is_test].copy()
audit["rows_after_tests_removed"] = len(o)
audit["cancelled_rows"] = int(o.status.eq("CANCELLED").sum())
refunds = o.loc[o.status.eq("REFUNDED")].copy()
audit["refund_rows"] = len(refunds)
audit["raw_missing_promo_code"] = int(raw.promo_code.isna().sum())
audit["raw_missing_delivered_minutes"] = int(raw.delivered_minutes.isna().sum())
assert refunds.gmv.lt(0).all() and refunds.order_id.str.endswith("-R").all()
refunds["parent_id"] = refunds.order_id.str.removesuffix("-R")
refunds["refund_gmv"] = -refunds.gmv
d = o.loc[o.status.eq("DELIVERED")].copy()
assert refunds.parent_id.isin(d.order_id).all()
assert d.order_id.is_unique and d.delivered_minutes.notna().all()
audit["clean_missing_delivered_minutes"] = int(d.delivered_minutes.isna().sum())
audit["unmatched_refund_rows"] = int((~refunds.parent_id.isin(d.order_id)).sum())
d = d.merge(refunds.groupby("parent_id", as_index=False).refund_gmv.sum(),
            left_on="order_id", right_on="parent_id", how="left", validate="one_to_one")
d = d.drop(columns="parent_id")
d["refund_gmv"] = d.refund_gmv.fillna(0)
d["net_gmv"] = d.gmv - d.refund_gmv
d["hour"] = d.placed_ist.dt.hour
d["order_date"] = d.placed_ist.dt.strftime("%Y-%m-%d")
d["placed_ist"] = d.placed_ist.dt.strftime("%Y-%m-%d %H:%M:%S")
d["band"] = d.hour.lt(4).map({True:"Night",False:"Day"})
d["on_time"] = d.delivered_minutes.le(d.promised_minutes).astype(int)
d = d.merge(rider_cost,on="hour",validate="many_to_one")
d = d.merge(assignment[["customer_id","experiment_group"]],on="customer_id",how="left",validate="many_to_one")
assert d.experiment_group.notna().all()
# The provided cost sheet defines this explicitly, independent of refund-adjusted GMV.
d["net_revenue"] = cost["gross_margin_on_goods"] * (d.gmv-d.discount) + d.delivery_fee
d["packaging_cost"] = cost["packaging_cost_per_order"]
d["variable_cm"] = d.net_revenue - d.rider_cost_per_order - d.packaging_cost
audit["delivered_orders"] = len(d)
audit["launch_delivered_orders"] = int(d.order_date.ge("2026-09-28").sum())
audit["night_orders_since_launch"] = int((d.order_date.ge("2026-09-28") & d.band.eq("Night")).sum())
# 8-week launch window: Sep 28 to Nov 22 inclusive. Build ALL enabled store-nights,
# including dates without orders, rather than attaching cost only to observed orders.
calendar = pd.DataFrame({"order_date":pd.date_range("2026-09-28","2026-11-22").strftime("%Y-%m-%d")})
store_nights = stores.loc[stores.night_enabled,["store_id","city"]].merge(calendar,how="cross")
counts = d.loc[d.band.eq("Night") & d.order_date.ge("2026-09-28")].groupby(["store_id","order_date"]).size().rename("night_orders").reset_index()
check = counts.merge(store_nights[["store_id","order_date"]],on=["store_id","order_date"],how="left",indicator=True)
assert check._merge.eq("both").all()
store_nights = store_nights.merge(counts,on=["store_id","order_date"],how="left",validate="one_to_one")
store_nights["night_orders"] = store_nights.night_orders.fillna(0).astype(int)
store_nights["fixed_cost"] = cost["night_store_cost_per_store_per_night_inr"]
audit["enabled_stores"] = int(stores.night_enabled.sum())
audit["store_nights"] = len(store_nights)
audit["zero_order_store_nights"] = int(store_nights.night_orders.eq(0).sum())
audit["night_fixed_cost"] = float(store_nights.fixed_cost.sum())
audit["remaining_duplicate_ids"] = int(d.order_id.duplicated().sum())
audit["remaining_test_orders"] = int(d.is_test.sum())
audit["remaining_noncanonical_cities"] = int(d.city.ne(d.store_id.map(canonical)).sum())
audit["remaining_utc_strings"] = int(d.placed_ist.str.endswith("Z").sum())
assert audit["rows_after_tests_removed"] == len(d) + len(refunds) + audit["cancelled_rows"]

db = sqlite3.connect(args.output/"zippto.sqlite")
d.to_sql("orders_clean",db,index=False,if_exists="replace")
assignment.to_sql("assignment",db,index=False,if_exists="replace")
store_nights.to_sql("store_nights",db,index=False,if_exists="replace")
pd.DataFrame([audit]).to_sql("audit",db,index=False,if_exists="replace")
db.executescript("""
DROP VIEW IF EXISTS launch_orders;
CREATE VIEW launch_orders AS SELECT * FROM orders_clean WHERE placed_ist >= '2026-09-28 00:00:00';
DROP VIEW IF EXISTS city_band_margin;
CREATE VIEW city_band_margin AS
SELECT o.city,o.band,COUNT(*) AS orders,SUM(gmv) AS gmv,SUM(refund_gmv) AS refunds,
       SUM(net_revenue) AS net_revenue,SUM(rider_cost_per_order) AS rider_cost,
       SUM(packaging_cost) AS packaging_cost,
       CASE WHEN o.band='Night' THEN (SELECT SUM(fixed_cost) FROM store_nights s WHERE s.city=o.city) ELSE 0 END AS fixed_cost,
       SUM(variable_cm) AS variable_cm
FROM launch_orders o GROUP BY o.city,o.band;
""")
# SQL blocks are labelled Q1...Q12; every answer is directly reproducible.
queries = (Path(__file__).with_name("answers.sql")).read_text().strip().split("-- Q")[1:]
rows = []
for block in queries:
    heading, sql = block.split("\n",1)
    n = int(heading.strip().split()[0])
    result = pd.read_sql_query(sql, db)
    print(f"\nQ{n}\n{result.to_string(index=False)}")
    rows.append({"question":n,"answer":result.to_json(orient="records"),"query":sql.strip()})
pd.DataFrame(rows).to_csv(args.output/"answer_table.csv",index=False)
(args.output/"audit.json").write_text(json.dumps(audit,indent=2))
print("\nAUDIT\n", json.dumps(audit,indent=2))
print("\nUNIT ECONOMICS\n",pd.read_sql_query("SELECT *, (variable_cm-fixed_cost)/orders AS cm_per_order FROM city_band_margin ORDER BY city,band",db).to_string(index=False))
print("\nREFUND ADJUSTED SENSITIVITY\n",pd.read_sql_query("SELECT band,ROUND((SUM(variable_cm)-SUM(fixed_cost)-0.22*SUM(refunds))/SUM(orders),2) AS alternative_cm FROM city_band_margin GROUP BY band",db).to_string(index=False))
db.close()
