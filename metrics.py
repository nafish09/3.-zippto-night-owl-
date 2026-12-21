"""Shared dashboard metrics and grounded, deterministic natural-language questions."""
from __future__ import annotations
import re
import pandas as pd

SUM_FIELDS = ["orders","gmv","net_gmv","refund_gmv","net_revenue","rider_cost","packaging_cost","fixed_cost","cm","on_time"]

def filter_data(frame, cities=None, bands=None, weeks=None, groups=None, hours=None):
    v = frame
    for column, selected in [("city",cities),("band",bands),("week",weeks),("experiment_group",groups),("hour",hours)]:
        if selected is not None:
            v = v[v[column].isin(selected)]
    return v

def totals(frame):
    s = frame[SUM_FIELDS].sum()
    n = int(s.orders)
    night = frame[(frame.band=="Night") & (frame.orders>0)]
    counts = night.groupby("customer_key").orders.sum()
    return {**{k:float(s[k]) for k in SUM_FIELDS}, "orders":n,
            "aov":float(s.gmv/n) if n else None,
            "cm_per_order":float(s.cm/n) if n else None,
            "on_time_pct":100*float(s.on_time/n) if n else None,
            "repeat_pct":100*float((counts>=2).mean()) if len(counts) else None,
            "night_customers":len(counts),
            "refund_pct":100*float(s.refund_gmv/s.gmv) if s.gmv else None}

def rollup(frame, dimensions):
    s=frame.groupby(dimensions, dropna=False, as_index=False)[SUM_FIELDS].sum()
    denom=s.orders.where(s.orders>0)
    s["aov"]=s.gmv/denom
    s["cm_per_order"]=s.cm/denom
    s["on_time_pct"]=100*s.on_time/denom
    s["refund_pct"]=100*s.refund_gmv/s.gmv.where(s.gmv>0)
    return s

def ask_data(question, frame):
    """No invented data/SQL. Rules select a metric and explicit filters; rejects unsupported intents."""
    q=question.lower().strip()
    if not q: return None
    if re.search(r"\b(forecast|predict|caus|significant|p.value|conversion|experiment lift)\b",q):
        return {"message":"Use the Experiment or Forecast tabs for that analysis. This chat answers descriptive dashboard questions."}
    cities = [c for c in ["Bengaluru","Gurugram","Hyderabad","Mumbai"] if c.lower() in q or (c=="Bengaluru" and "bangalore" in q) or (c=="Gurugram" and "gurgaon" in q)]
    bands = ["Night"] if re.search(r"\bnight\b",q) and not re.search(r"\bday\b",q) else ["Day"] if re.search(r"\bday\b",q) and not re.search(r"\bnight\b",q) else None
    groups = ["free_delivery"] if "free delivery" in q and "control" not in q else ["control"] if "control" in q and "free delivery" not in q else None
    weeks = sorted({int(w) for w in re.findall(r"\bweek\s*(\d+)\b",q)}) or None
    v=filter_data(frame,cities or None,bands,weeks,groups)
    if "repeat" in q: metric,label,fmt="repeat_pct","Night repeat rate","{:.2f}%"
    elif "refund" in q: metric,label,fmt="refund_pct","Refund rate","{:.2f}%"
    elif "on time" in q or "on-time" in q: metric,label,fmt="on_time_pct","On-time delivery","{:.2f}%"
    elif "margin" in q or "profit" in q: metric,label,fmt="cm_per_order","Contribution margin/order","INR {:,.2f}"
    elif "aov" in q or "average order" in q: metric,label,fmt="aov","Average order value","INR {:,.2f}"
    elif "net gmv" in q: metric,label,fmt="net_gmv","Net GMV","INR {:,.2f}"
    elif "gmv" in q: metric,label,fmt="gmv","Gross GMV","INR {:,.2f}"
    elif re.search(r"\borders?\b",q): metric,label,fmt="orders","Delivered orders","{:,.0f}"
    else: return {"message":"Try orders, gross or net GMV, AOV, margin, on-time, refund rate, or night repeat rate. Add a city, day/night, group or week."}
    dimensions=[]
    if "by city" in q or "rank" in q or "worst city" in q or "best city" in q: dimensions.append("city")
    if "by week" in q: dimensions.append("week")
    if "night" in q and "day" in q: dimensions.append("band")
    if "free delivery" in q and "control" in q: dimensions.append("experiment_group")
    context=f"Selected dashboard slice; cities={cities or 'all'}, bands={bands or 'all'}, weeks={weeks or 'all'}, groups={groups or 'all'}."
    if v.empty: return {"message":"No records match those filters. "+context}
    if dimensions:
        records=[]
        for keys, group in v.groupby(dimensions):
            keys=keys if isinstance(keys,tuple) else (keys,)
            value=totals(group)[metric]
            records.append({**dict(zip(dimensions,keys)),label:fmt.format(value) if value is not None else "N/A","_sort":value})
        result=pd.DataFrame(records).sort_values("_sort",ascending="worst" in q).drop(columns="_sort")
        return {"message":label+". "+context,"table":result}
    value=totals(v)[metric]
    return {"message":f"{label}: {fmt.format(value) if value is not None else 'N/A'}. {context}"}
