import json, unittest, sqlite3
from pathlib import Path
import pandas as pd
import numpy as np
from metrics import totals, rollup, filter_data, ask_data
ROOT=Path(__file__).resolve().parents[1]

class AnalyticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=pd.read_csv(ROOT/"dashboard_data/orders_analytics.csv.gz")
        cls.audit=json.loads((ROOT/"artifacts/audit.json").read_text())
        cls.a=pd.read_csv(ROOT/"artifacts/answer_table.csv")
        cls.e=pd.read_csv(ROOT/"artifacts/experiment_effects.csv")
    def q(self,n):return json.loads(self.a.loc[self.a.question.eq(n),"answer"].iloc[0])
    def test_cleaning_reconciliation(self):
        a=self.audit
        self.assertEqual(a["raw_rows"]-a["duplicate_order_rows"]-a["test_rows_after_dedup"]-a["cancelled_rows"]-a["refund_rows"],a["delivered_orders"])
        self.assertEqual(a["remaining_duplicate_ids"],0)
        self.assertEqual(a["remaining_test_orders"],0)
        self.assertEqual(a["unmatched_refund_rows"],0)
        self.assertEqual(self.q(1)[0]["delivered_orders"],316981)
        self.assertEqual(self.q(10)[0]["duplicate_order_rows"],3702)
        self.assertEqual(self.q(11)[0]["raw_utc_rows"],102224)
    def test_all_question_results_against_dashboard(self):
        all_=totals(self.d); night=totals(filter_data(self.d,bands=["Night"]));day=totals(filter_data(self.d,bands=["Day"]))
        self.assertEqual(all_["orders"],173726); self.assertEqual(night["orders"],29343)
        self.assertAlmostEqual(100*night["orders"]/all_["orders"],self.q(3)[0]["night_share_pct"],places=4)
        cities=rollup(self.d,["city"]).sort_values("net_gmv",ascending=False)
        for observed,expected in zip(cities.itertuples(),self.q(2)):
            self.assertEqual(observed.city,expected["city"]); self.assertAlmostEqual(observed.net_gmv,expected["net_gmv_inr"],places=2)
        for band,k in [("Day",day),("Night",night)]:
            lookup=lambda q,key:next(x[key] for x in self.q(q) if x["band"]==band)
            self.assertAlmostEqual(k["aov"],lookup(4,"aov_inr"),places=2)
            self.assertAlmostEqual(k["on_time_pct"],lookup(5,"on_time_pct"),places=4)
            self.assertAlmostEqual(k["cm_per_order"],lookup(6,"cm_per_order_inr"),places=2)
            self.assertAlmostEqual(k["refund_pct"],lookup(9,"refund_pct"),places=4)
        city=rollup(filter_data(self.d,bands=["Night"]),["city"]).sort_values("cm_per_order").iloc[0]
        self.assertEqual(city.city,self.q(7)[0]["city"])
        self.assertAlmostEqual(city.cm_per_order,self.q(7)[0]["cm_per_order_inr"],places=2)
        self.assertAlmostEqual(night["repeat_pct"],self.q(8)[0]["repeat_pct"],places=4)
        self.assertEqual(night["night_customers"],8968)
    def test_fixed_cost(self):
        self.assertAlmostEqual(self.d.fixed_cost.sum(),16*56*2300,places=2)
        self.assertTrue(np.allclose(self.d.cm,self.d.net_revenue-self.d.rider_cost-self.d.packaging_cost-self.d.fixed_cost,atol=1e-6))
        self.assertEqual(self.d.loc[self.d.band.eq("Day"),"fixed_cost"].sum(),0)
    def test_filters_and_drilldown(self):
        f=filter_data(self.d,["Mumbai"],["Night"],[9],["free_delivery"])
        self.assertGreater(totals(f)["orders"],0)
        self.assertTrue(f.city.eq("Mumbai").all() and f.band.eq("Night").all() and f.week.eq(9).all() and f.experiment_group.eq("free_delivery").all())
        self.assertEqual(rollup(f,["hour"]).orders.sum(),f.orders.sum())
        self.assertEqual(totals(filter_data(self.d,cities=[]))["orders"],0)
        self.assertIsNone(totals(filter_data(self.d,bands=["Day"]))["repeat_pct"])
    def test_assigned_experiment_denominator(self):
        row=self.q(12)[0]
        f=filter_data(self.d,bands=["Night"],groups=["free_delivery"])
        c=filter_data(self.d,bands=["Night"],groups=["control"])
        self.assertEqual(f.orders.sum(),row["free_night_orders"])
        self.assertEqual(c.orders.sum(),row["control_night_orders"])
        self.assertEqual(row["free_users"]+row["control_users"],42000)
        self.assertAlmostEqual(f.orders.sum()/row["free_users"],row["free_night_orders_per_user"],places=6)
        self.assertAlmostEqual(c.orders.sum()/row["control_users"],row["control_night_orders_per_user"],places=6)
        self.assertAlmostEqual(100*((f.orders.sum()/row["free_users"])/(c.orders.sum()/row["control_users"])-1),row["lift_pct"],places=4)
    def test_chat_grounding(self):
        x=ask_data("Night orders in Mumbai week 9",self.d)
        expected=totals(filter_data(self.d,["Mumbai"],["Night"],[9]))["orders"]
        self.assertIn(f"{expected:,}",x["message"])
        compare=ask_data("Compare night and day margin by city",self.d)
        self.assertEqual(len(compare["table"]),8)
        self.assertIn("No records",ask_data("Night orders in Hyderabad",filter_data(self.d,cities=["Mumbai"]))["message"])
        self.assertIn("descriptive",ask_data("forecast",self.d)["message"])
    def test_cost_only_empty_night_row(self):
        # Full fixed-cost accounting must retain a cost row even when no orders exist.
        empty=self.d.head(1).copy()
        for col in ["orders","gmv","net_gmv","refund_gmv","net_revenue","rider_cost","packaging_cost","on_time"]:empty[col]=0
        empty["fixed_cost"]=2300; empty["cm"]=-2300; empty["band"]="Night";empty["customer_key"]=-1
        k=totals(empty)
        self.assertEqual(k["orders"],0);self.assertEqual(k["cm"],-2300);self.assertIsNone(k["cm_per_order"])
    def test_public_data_minimization(self):
        self.assertNotIn("customer_id",self.d.columns);self.assertNotIn("order_id",self.d.columns);self.assertNotIn("created_at",self.d.columns)
    def test_sql_rerun(self):
        db=ROOT/"output/zippto.sqlite"
        if not db.exists(): self.skipTest("Recreate private SQLite with clean.py to rerun SQL")
        with sqlite3.connect(db) as con:
            for r in self.a.itertuples(index=False):
                actual=pd.read_sql_query(r.query,con)
                expected=pd.DataFrame(json.loads(r.answer))
                pd.testing.assert_frame_equal(actual,expected,check_dtype=False,check_exact=False,atol=1e-7)
if __name__=="__main__":unittest.main()
