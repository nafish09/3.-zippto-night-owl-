"""Compute dashboards, unit economics, experiment inference, and bonus analyses."""
import argparse, json, sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument("data",type=Path)
parser.add_argument("--db",type=Path,default=ROOT/"output/zippto.sqlite")
args=parser.parse_args()
out=ROOT/"artifacts"; out.mkdir(exist_ok=True)
dd=ROOT/"dashboard_data"; dd.mkdir(exist_ok=True)
db=sqlite3.connect(args.db)
d=pd.read_sql_query("SELECT * FROM orders_clean",db)
calendar=pd.read_sql_query("SELECT * FROM store_nights",db)
a=pd.read_sql_query("SELECT * FROM assignment",db).merge(pd.read_csv(args.data/"customers.csv"),on="customer_id",validate="one_to_one")
db.close()
a["customer_key"]=np.arange(len(a),dtype=int)
assert len(a)==42000 and a.customer_id.is_unique
d=d.merge(a[["customer_id","customer_key"]],on="customer_id",validate="many_to_one")
d["date"]=pd.to_datetime(d.order_date)
d["week"]=((d.date-pd.Timestamp("2026-08-03")).dt.days//7+1).astype(int)
d["orders"]=1
d["rider_cost"]=d.rider_cost_per_order
d["fixed_cost"]=0.
post=d[d.week.ge(9)].copy()
night=post[post.band.eq("Night")].copy()
costs=calendar[["store_id","order_date","fixed_cost","night_orders"]]
night=night.drop(columns="fixed_cost").merge(costs,on=["store_id","order_date"],validate="many_to_one")
assert len(night)==post.band.eq("Night").sum() and night.night_orders.gt(0).all()
night["fixed_cost"]=night.fixed_cost/night.night_orders
post.loc[post.band.eq("Night"),"fixed_cost"]=post.loc[post.band.eq("Night"),"order_id"].map(night.set_index("order_id").fixed_cost)
post["cm"]=post.variable_cm-post.fixed_cost
# Support zero-order store-nights even though this particular dataset has none.
# Allocate their cost equally across night hours and in proportion to city-assigned group counts;
# synthetic cost-only rows contribute no orders, GMV or customers.
empty=calendar[calendar.night_orders.eq(0)].copy()
extra=[]
for row in empty.itertuples(index=False):
    group_shares=a[a.city.eq(row.city)].experiment_group.value_counts(normalize=True)
    for group,share in group_shares.items():
        for hour in range(4):
            week=(pd.Timestamp(row.order_date)-pd.Timestamp("2026-08-03")).days//7+1
            extra.append(dict(city=row.city,store_id=row.store_id,week=week,hour=hour,band="Night",
                experiment_group=group,customer_key=-1,orders=0,gmv=0,net_gmv=0,refund_gmv=0,
                net_revenue=0,rider_cost=0,packaging_cost=0,fixed_cost=row.fixed_cost*share/4,
                cm=-row.fixed_cost*share/4,on_time=0))
cols=["city","store_id","week","hour","band","experiment_group","customer_key","orders","gmv","net_gmv","refund_gmv","net_revenue","rider_cost","packaging_cost","fixed_cost","cm","on_time"]
dash=pd.concat([post[cols],pd.DataFrame(extra,columns=cols)],ignore_index=True) if extra else post[cols].copy()
# Customer key is a surrogate used only to compute repeat counts; never publish raw IDs.
dash=dash.groupby(cols[:7],as_index=False)[cols[7:]].sum() 
assert np.isclose(dash.fixed_cost.sum(),calendar.fixed_cost.sum())
assert len(post)==dash.orders.sum()
dash.to_csv(dd/"orders_analytics.csv.gz",index=False,compression="gzip",float_format="%.9f")
from metrics import rollup,totals
unit=rollup(dash,["city","band"]); unit.to_csv(out/"city_band_economics.csv",index=False)
rollup(dash,["city","hour"]).to_csv(out/"city_hour_economics.csv",index=False)
rollup(dash,["week","band"]).to_csv(out/"weekly_economics.csv",index=False)
summary={k:totals(dash[dash.band.eq(k)]) for k in ["Day","Night"]}
summary["All"]=totals(dash)
summary["night_fixed_cost"]=float(calendar.fixed_cost.sum())
summary["store_nights"]=len(calendar)
summary["empty_store_nights"]=len(empty)
summary["total_post_users"]=len(a)
# All assigned customers appear, including zero post-launch orders.
user=a[["customer_key","experiment_group","city","signup_date"]].copy().set_index("customer_key")
def per_user(data,prefix):
    g=data.groupby("customer_key").agg(orders=("orders","sum"),gmv=("gmv","sum"),variable_cm=("variable_cm","sum") if "variable_cm" in data else ("cm","sum"),cm=("cm","sum") if "cm" in data else ("gmv","size"))
    return g.add_prefix(prefix)
user=user.join(per_user(post[post.band.eq("Night")],"night_")).join(per_user(post[post.band.eq("Day")],"day_"))
user=user.join(d[d.week.lt(9)].groupby("customer_key").orders.sum().rename("pre_orders"))
num=[c for c in user if c not in ["experiment_group","city","signup_date"]]
user[num]=user[num].fillna(0)
user["night_conversion"]=(user.night_orders>0).astype(int)
user["day_conversion"]=(user.day_orders>0).astype(int)
user["post_cm"]=user.night_cm+user.day_cm
user["signup_age_days"]=(pd.Timestamp("2026-09-28")-pd.to_datetime(user.signup_date)).dt.days
if extra:
    overhead=pd.DataFrame(extra).groupby("experiment_group").fixed_cost.sum()
    user["night_cm"]-=user.experiment_group.map(overhead).fillna(0)/user.experiment_group.map(user.experiment_group.value_counts())
    user["post_cm"]=user.night_cm+user.day_cm
free=user[user.experiment_group.eq("free_delivery")]
control=user[user.experiment_group.eq("control")]
def mean_test(label,col,scale=1.):
    x=free[col].to_numpy(float)*scale; y=control[col].to_numpy(float)*scale
    diff=x.mean()-y.mean()
    vx=x.var(ddof=1)/len(x); vy=y.var(ddof=1)/len(y)
    se=np.sqrt(vx+vy)
    if se:
        df=(vx+vy)**2/(vx**2/(len(x)-1)+vy**2/(len(y)-1))
        half=stats.t.ppf(.975,df)*se
        p=2*stats.t.sf(abs(diff/se),df)
    else: half=0.; p=1. if diff==0 else 0.
    return dict(metric=label,free=float(x.mean()),control=float(y.mean()),difference=float(diff),ci_low=float(diff-half),ci_high=float(diff+half),p_value=float(p),method="Welch t, user-level")
def ratio_test(label,numer,denom):
    # Ratio of sums (order weighted), with user-clustered delta-method uncertainty.
    def group(frame):
        y=frame[numer].to_numpy(float); n=frame[denom].to_numpy(float)
        r=y.sum()/n.sum()
        influence=(y-r*n)/n.mean()
        return r,influence.var(ddof=1)/len(y)
    r1,v1=group(free); r0,v0=group(control)
    diff=r1-r0; se=np.sqrt(v1+v0)
    return dict(metric=label,free=float(r1),control=float(r0),difference=float(diff),ci_low=float(diff-1.96*se),ci_high=float(diff+1.96*se),p_value=float(2*stats.norm.sf(abs(diff/se))) if se else 1.,method="User-clustered delta method")
rows=[mean_test("Night conversion (%)","night_conversion",100),
      mean_test("Night orders / assigned user","night_orders"),
      ratio_test("Night AOV (INR)","night_gmv","night_orders"),
      mean_test("Night variable CM / assigned user (INR)","night_variable_cm"),
      mean_test("Night full CM / assigned user (INR)","night_cm"),
      ratio_test("Night full CM / order (INR)","night_cm","night_orders"),
      mean_test("Day orders / assigned user","day_orders"),
      mean_test("All-period post-launch CM / user (INR)","post_cm")]
effects=pd.DataFrame(rows)
effects.to_csv(out/"experiment_effects.csv",index=False)
# SRM + pre-treatment balance diagnostics.
ct=pd.crosstab(user.city,user.experiment_group)
chi=stats.chi2_contingency(ct)
srm=stats.binomtest(len(free),len(user),.5)
balance=dict(free_users=len(free),control_users=len(control),expected_each=len(user)/2,srm_p=float(srm.pvalue),
             city_balance_p=float(chi.pvalue),city_counts=ct.to_dict(),
             baseline_orders=mean_test("Pre-launch orders / assigned user","pre_orders"),
             signup_age=mean_test("Signup age (days)","signup_age_days"))
fee=post[post.band.eq("Night")].groupby("experiment_group").delivery_fee.agg(["count","mean",lambda v:(v==0).mean()])
balance["delivery_fee_check"]={g:{"orders":int(x.iloc[0]),"mean_fee":float(x.iloc[1]),"zero_fee_share":float(x.iloc[2])} for g,x in fee.iterrows()}
# Weekly novelty analysis: each group denominator remains its entire assignment.
weekly=post[post.band.eq("Night")].groupby(["customer_key","week"]).orders.sum().unstack(fill_value=0).reindex(index=user.index,columns=range(9,17),fill_value=0)
wk=[]
for w in range(9,17):
    user["weekly_orders"]=weekly[w]
    free=user[user.experiment_group.eq("free_delivery")]; control=user[user.experiment_group.eq("control")]
    r=mean_test("Weekly night orders/user","weekly_orders")
    r.update(week=w,lift_pct=100*(r["free"]/r["control"]-1) if r["control"]>0 else None)
    wk.append(r)
user["early_to_late"]=weekly[[15,16]].mean(axis=1)-weekly[[9,10]].mean(axis=1)
free=user[user.experiment_group.eq("free_delivery")]; control=user[user.experiment_group.eq("control")]
novelty=mean_test("Treatment effect change: final two vs first two weeks","early_to_late")
pd.DataFrame(wk).to_csv(out/"weekly_experiment.csv",index=False)
balance["novelty_contrast"]=novelty
# Sensitivity: adjust for pre-treatment signup age, baseline ordering and city.
# OLS with HC1 heteroskedasticity-robust standard errors, using all assigned people.
city_dummies=pd.get_dummies(user.city,drop_first=True,dtype=float)
age=(user.signup_age_days-user.signup_age_days.mean())/user.signup_age_days.std()
pre=(user.pre_orders-user.pre_orders.mean())/user.pre_orders.std()
X=np.column_stack([np.ones(len(user)),user.experiment_group.eq("free_delivery").astype(float),age,pre,city_dummies.to_numpy()])
bread=np.linalg.inv(X.T@X)
adjusted=[]
for col in ["night_orders","night_variable_cm"]:
    y=user[col].to_numpy(float); b=bread@X.T@y; resid=y-X@b
    meat=X.T@(X*resid[:,None]**2)
    cov=bread@meat@bread*len(y)/(len(y)-X.shape[1])
    se=np.sqrt(cov[1,1])
    adjusted.append(dict(metric=col,difference=float(b[1]),ci_low=float(b[1]-1.96*se),ci_high=float(b[1]+1.96*se),p_value=float(2*stats.norm.sf(abs(b[1]/se)))))
balance["covariate_adjusted_sensitivity"]=adjusted
# Relative frequency lift: log-ratio delta method at assigned-user level.
x=free.night_orders.to_numpy(float); y=control.night_orders.to_numpy(float)
log_ratio=np.log(x.mean()/y.mean())
log_se=np.sqrt(x.var(ddof=1)/(len(x)*x.mean()**2)+y.var(ddof=1)/(len(y)*y.mean()**2))
balance["frequency_relative_lift"]={"lift_pct":float(100*(np.exp(log_ratio)-1)),"ci_low_pct":float(100*(np.exp(log_ratio-1.96*log_se)-1)),"ci_high_pct":float(100*(np.exp(log_ratio+1.96*log_se)-1))}
balance["signup_age_smd"]=float((free.signup_age_days.mean()-control.signup_age_days.mean())/np.sqrt((free.signup_age_days.var()+control.signup_age_days.var())/2))

(out/"randomization.json").write_text(json.dumps(balance,indent=2))
# Bonus: descriptive association of daytime use, plus randomized spillover effect.
day_pre=d[(d.week.lt(9)) & d.band.eq("Day")].groupby("customer_key").orders.sum()
user["pre_day"]=day_pre.reindex(user.index,fill_value=0)
user["night_user"]=user.night_conversion.eq(1)
bonus=user.groupby("night_user").agg(users=("night_user","size"),pre_day_orders_per_user=("pre_day","mean"),post_day_orders_per_user=("day_orders","mean")).reset_index()
bonus["change"]=bonus.post_day_orders_per_user-bonus.pre_day_orders_per_user
bonus.to_csv(out/"daytime_bonus.csv",index=False)
# Eight post-launch observations: compare simple candidate models via rolling origin, train>=4.
history=post[post.band.eq("Night")].groupby("week").orders.sum().reindex(range(9,17),fill_value=0).astype(float)
def forecast(train,h,model):
    if model=="Last week": return np.repeat(train[-1],h)
    if model=="Recent 3-week mean": return np.repeat(np.mean(train[-3:]),h)
    if model=="Linear trend":
        b,a=np.polyfit(np.arange(len(train)),train,1)
        return np.maximum(0,a+b*np.arange(len(train),len(train)+h))
    raise ValueError(model)
models=["Last week","Recent 3-week mean","Linear trend"]
validation=[]
for m in models:
    errors=[float(history.iloc[k]-forecast(history.iloc[:k].to_numpy(),1,m)[0]) for k in range(4,len(history))]
    validation.append(dict(model=m,mae=float(np.mean(np.abs(errors))),rmse=float(np.sqrt(np.mean(np.square(errors)))),errors=errors))
best=min(validation,key=lambda x:x["mae"])
pred=forecast(history.to_numpy(),4,best["model"])
# Heuristic prediction band, not a calibrated statistical interval: only 4 validation errors.
band=max(abs(x) for x in best["errors"])
f=pd.DataFrame({"week":range(9,21),"actual":list(history)+[np.nan]*4,"forecast":[np.nan]*8+list(pred),"lower_scenario":[np.nan]*8+list(np.maximum(0,pred-band)),"upper_scenario":[np.nan]*8+list(pred+band)})
f.to_csv(out/"forecast.csv",index=False)
(out/"forecast_validation.json").write_text(json.dumps({"selected_model":best["model"],"models":validation,"band_method":"plus/minus largest absolute one-step validation error; illustrative, not a confidence interval"},indent=2))
(out/"summary.json").write_text(json.dumps(summary,indent=2))
print("EXPERIMENT\n",effects.to_string(index=False))
print("BALANCE\n",json.dumps(balance,indent=2))
print("WEEKLY\n",pd.DataFrame(wk).to_string(index=False))
print("BONUS\n",bonus.to_string(index=False))
print("FORECAST\n",f.to_string(index=False))
print("MODEL",best)
print("SUMMARY\n",json.dumps(summary,indent=2))
