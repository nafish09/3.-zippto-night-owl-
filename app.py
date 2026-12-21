"""Zippto Night Owl: Streamlit dashboard. Run: streamlit run app.py"""
from pathlib import Path
import json
import pandas as pd
import streamlit as st
from metrics import filter_data, totals, rollup, ask_data

ROOT=Path(__file__).resolve().parent
ART=ROOT/"artifacts"
st.set_page_config(page_title="Zippto | Night Owl",page_icon="🌙",layout="wide",initial_sidebar_state="expanded")
st.markdown("""
<style>
[data-testid="stAppViewContainer"] {background:#f5f7fa;}
[data-testid="stHeader"] {background:#f5f7fa;}
[data-testid="stSidebar"] {background:#e8eff5;}
[data-testid="stMetric"] {background:white;border:1px solid #d9e3ec;border-radius:12px;padding:14px 16px;box-shadow:0 2px 7px rgba(25,45,60,.06);}
[data-testid="stMetricLabel"] {color:#476075;}
h1,h2,h3 {letter-spacing:-.025em;color:#193247;}
.block-container {padding-top:2rem;padding-bottom:3rem;max-width:1400px;}
</style>
""", unsafe_allow_html=True)

@st.cache_data
def load():
    d=pd.read_csv(ROOT/"dashboard_data/orders_analytics.csv.gz")
    return d,pd.read_csv(ART/"experiment_effects.csv"),pd.read_csv(ART/"weekly_experiment.csv"),json.loads((ART/"randomization.json").read_text()),pd.read_csv(ART/"forecast.csv"),pd.read_csv(ART/"daytime_bonus.csv"),json.loads((ART/"audit.json").read_text())
data,experiment,weekly,balance,forecast,bonus,audit=load()

def inr(v): return "—" if v is None or pd.isna(v) else f"₹{v:,.2f}"
def pct(v): return "—" if v is None or pd.isna(v) else f"{v:.2f}%"
def money_short(v):
    return f"₹{v/1e7:.2f} Cr" if abs(v)>=1e7 else f"₹{v/1e5:.2f} L" if abs(v)>=1e5 else inr(v)
def multi(label,items,format_func=lambda x:x):
    return st.sidebar.multiselect(label,items,default=items,format_func=format_func)
st.sidebar.title("ZIPPTO / NIGHT OWL")
st.sidebar.caption("IST • 28 Sep–22 Nov 2026")
cities=multi("City",sorted(data.city.unique()))
bands=multi("Hour band",["Day","Night"])
weeks=multi("Week",sorted(data.week.unique()),lambda x:f"Week {x}")
groups=multi("Experiment group",["control","free_delivery"],lambda x:x.replace("_"," ").title())
st.sidebar.caption("Filters apply to Overview, Drill-down and Ask the data. Experiment and forecast use the full population.")
filtered=filter_data(data,cities,bands,weeks,groups)
# Separate full-assignment readout from exploratory order filtering to avoid denominator mistakes.
st.title("Night Owl | business performance")
st.caption("Delivered orders only • Day vs midnight–04:00 IST • Week 9–16 since launch")
tab1,tab2,tab3,tab4,tab5,tab6=st.tabs(["Overview","Drill-down","Experiment","Forecast & spillover","12 answers & quality","Ask the data"])
with tab1:
    k=totals(filtered)
    c=st.columns(3)
    c[0].metric("Delivered orders",f"{k['orders']:,}")
    c[1].metric("Gross GMV",money_short(k["gmv"]))
    c[2].metric("Average order value",inr(k["aov"]))
    c=st.columns(3)
    c[0].metric("Contribution margin / order",inr(k["cm_per_order"]))
    c[1].metric("Night repeat rate",pct(k["repeat_pct"]))
    c[2].metric("On-time delivery",pct(k["on_time_pct"]))
    st.caption("Night repeat is two or more night orders among customers with a night order in the selected slice. A day-only selection has no night-repeat denominator. Net GMV "+money_short(k["net_gmv"])+".")
    if not k["orders"]:
        st.warning("No orders match these filters. Select at least one value in each filter.")
    else:
        band=rollup(filtered,["band"])
        left,right=st.columns(2)
        with left:
            st.subheader("Margin per order • day vs night")
            st.bar_chart(band,x="band",y="cm_per_order",color="#153E60",x_label="Hour band",y_label="INR per order",horizontal=False)
        with right:
            st.subheader("Weekly order volume")
            trend=rollup(filtered,["week","band"])
            st.line_chart(trend,x="week",y="orders",color="band",x_label="Week",y_label="Orders")
        st.subheader("Contribution economics by city")
        by=rollup(filtered,["city","band"])
        st.bar_chart(by,x="city",y="cm_per_order",color="band",stack=False,x_label="City",y_label="INR / order")
        st.subheader("Revenue to contribution bridge")
        bridge=pd.DataFrame({"Component":["Net revenue","Rider cost","Packaging","Night store cost","Contribution"],"INR":[k["net_revenue"],-k["rider_cost"],-k["packaging_cost"],-k["fixed_cost"],k["cm"]]})
        st.bar_chart(bridge,x="Component",y="INR",color="#256B86",horizontal=True)
        st.dataframe(by[["city","band","orders","gmv","net_gmv","aov","cm_per_order","on_time_pct","refund_pct"]].style.format({"gmv":"{:,.2f}","net_gmv":"{:,.2f}","aov":"{:,.2f}","cm_per_order":"{:,.2f}","on_time_pct":"{:.2f}%","refund_pct":"{:.2f}%"}),hide_index=True,use_container_width=True)
with tab2:
    st.subheader("Explore city → store → hour")
    if filtered.empty: st.info("Choose filters to see detail.")
    else:
        city=st.selectbox("Drill into city",["All"]+sorted(filtered.city.unique().tolist()))
        drill=filtered if city=="All" else filtered[filtered.city.eq(city)]
        store=st.selectbox("Store",["All"]+sorted(drill.store_id.unique().tolist()))
        if store!="All": drill=drill[drill.store_id.eq(store)]
        st.caption("The fixed store-night cost is allocated once across all of its delivered orders. Cost-only empty store-nights retain their overhead.")
        hourly=rollup(drill,["hour"])
        st.line_chart(hourly,x="hour",y="orders",x_label="IST hour (0–23)",y_label="Orders")
        st.bar_chart(hourly,x="hour",y="cm_per_order",x_label="IST hour",y_label="INR/order",color="#256B86")
        per_store=rollup(drill,["store_id","band"])
        st.dataframe(per_store,hide_index=True,use_container_width=True)
        st.download_button("Download this drill-down",per_store.to_csv(index=False),"drilldown.csv","text/csv")
with tab3:
    st.subheader("Free delivery vs control | intent to treat")
    st.caption("Full 42,000 assigned users. Orders with zero frequency remain in the denominator. 95% intervals and two-sided tests.")
    frequency=experiment.loc[experiment.metric.eq("Night orders / assigned user")].iloc[0]
    cm=experiment.loc[experiment.metric.eq("Night variable CM / assigned user (INR)")].iloc[0]
    lift=balance["frequency_relative_lift"]
    c=st.columns(3)
    c[0].metric("Night frequency lift",f"{lift['lift_pct']:.2f}%")
    c[1].metric("Variable CM effect/user",inr(cm.difference))
    c[2].metric("Sample-ratio mismatch p",f"{balance['srm_p']:.3f}")
    st.caption(f"Frequency lift 95% CI: {lift['ci_low_pct']:.2f}% to {lift['ci_high_pct']:.2f}%. Signup age was slightly imbalanced; adjusted sensitivity retained the frequency effect.")
    st.dataframe(experiment.style.format({"free":"{:.4f}","control":"{:.4f}","difference":"{:.4f}","ci_low":"{:.4f}","ci_high":"{:.4f}","p_value":"{:.2e}"}),hide_index=True,use_container_width=True)
    st.subheader("Novelty: weekly night orders per assigned user")
    st.line_chart(weekly,x="week",y=["free","control"],x_label="Week",y_label="Night orders per assigned user")
    st.bar_chart(weekly,x="week",y="lift_pct",x_label="Week",y_label="Relative lift (%)",color="#256B86")
    st.write("No detectable conversion or AOV effect at the 5% threshold. Frequency increased, while margin fell. Weekly lift faded toward zero by week 16.")
    st.caption("Full-margin intervals are conditional on observed store-cost allocation. Variable margin per assigned user is the cleaner incremental estimand. AOV is conditional on placed orders; weak evidence does not prove no effect.")
    with st.expander("Randomisation checks and adjusted sensitivity"): st.json(balance)
with tab4:
    st.subheader("Four-week night demand forecast")
    st.line_chart(forecast,x="week",y=["actual","forecast","lower_scenario","upper_scenario"],x_label="Week",y_label="Night orders")
    st.dataframe(forecast[forecast.week.ge(17)],hide_index=True,use_container_width=True)
    v=json.loads((ART/"forecast_validation.json").read_text())
    st.caption(f"Selected: {v['selected_model']}. Only 8 post-launch weekly points; validation is 4 one-step folds. Scenario bounds are not a 95% prediction interval.")
    st.dataframe(pd.DataFrame(v["models"]).drop(columns="errors"),hide_index=True)
    st.subheader("Do night users order more by day?")
    st.dataframe(bonus,hide_index=True,use_container_width=True)
    st.caption("Night-user cohorts are defined post-treatment, so this is descriptive, not causal. Randomised day-frequency spillover is in the Experiment tab.")
with tab5:
    st.subheader("Reproducible answer key")
    answers=pd.read_csv(ART/"answer_table.csv")
    for r in answers.itertuples(index=False):
        with st.expander(f"Question {r.question}",expanded=False):
            st.dataframe(pd.DataFrame(json.loads(r.answer)),hide_index=True)
            st.code(r.query,language="sql")
    st.download_button("Download 12-answer CSV",answers.to_csv(index=False),"answer_table.csv","text/csv")
    st.subheader("Cleaning audit")
    st.dataframe(pd.DataFrame(list(audit.items()),columns=["Check","Count"]),hide_index=True,use_container_width=True)
    st.caption("Exact row duplicates miss city spelling variants; deduplicate normalized order IDs. Negative refund rows link on the original ID minus the -R suffix.")
with tab6:
    st.subheader("Ask the data")
    st.caption("Deterministic, grounded question-to-metric assistant. It queries your selected slice; it does not generate SQL or invent figures. No API key needed.")
    with st.form("ask"):
        question=st.text_input("Question",placeholder="Compare night and day margin by city")
        submit=st.form_submit_button("Ask")
    if submit:
        response=ask_data(question,filtered)
        if response:
            st.write(response["message"])
            if "table" in response: st.dataframe(response["table"],hide_index=True,use_container_width=True)
        else: st.info("Enter a question.")
    st.caption("Examples: Net GMV by city • Night orders in Mumbai week 9 • Night repeat rate • Compare night and day margin by city.")
