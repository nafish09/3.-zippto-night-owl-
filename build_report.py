"""Generate the final reproducible PDF report from analysis artifacts."""
from pathlib import Path
import json, textwrap, html
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image, KeepTogether

ROOT=Path(__file__).resolve().parent
ART=ROOT/"artifacts"
audit=json.loads((ART/"audit.json").read_text())
s=json.loads((ART/"summary.json").read_text())
b=json.loads((ART/"randomization.json").read_text())
a=pd.read_csv(ART/"answer_table.csv")
e=pd.read_csv(ART/"experiment_effects.csv")
u=pd.read_csv(ART/"city_band_economics.csv")
w=pd.read_csv(ART/"weekly_experiment.csv")
f=pd.read_csv(ART/"forecast.csv")
bonus=pd.read_csv(ART/"daytime_bonus.csv")
navy="#173E54"; teal="#147D83"; orange="#C44C41"; ink="#273D49"; light="#EAF3F5"
chart_dir=ROOT/"output/report_charts"; chart_dir.mkdir(parents=True,exist_ok=True)
plt.rcParams.update({"font.size":9,"axes.spines.top":False,"axes.spines.right":False,"axes.labelcolor":ink,"xtick.color":ink,"ytick.color":ink})
# Report graphics are derived from actual results.
fig,ax=plt.subplots(figsize=(7.5,2.5)); p=u.pivot(index="city",columns="band",values="cm_per_order").reindex(["Bengaluru","Mumbai","Gurugram","Hyderabad"])
p[["Day","Night"]].plot(kind="bar",ax=ax,color=[teal,orange],rot=0); ax.axhline(0,color=ink,lw=.8); ax.set_ylabel("INR / delivered order"); ax.set_xlabel(""); ax.legend(frameon=False,ncol=2,loc="upper center",bbox_to_anchor=(.5,1.21))
for container in ax.containers: ax.bar_label(container,fmt="%.1f",fontsize=8,padding=2)
ax.set_ylim(-65,120);fig.tight_layout();fig.savefig(chart_dir/"city.png",dpi=180,bbox_inches="tight");plt.close(fig)
fig,ax=plt.subplots(figsize=(7.5,2.55)); ax.plot(w.week,w.free,"o-",color=teal,label="Free delivery");ax.plot(w.week,w.control,"o-",color=navy,label="Control");ax.set_xlabel("Week since dataset start");ax.set_ylabel("Night orders / assigned user");ax.set_xticks(w.week);ax.legend(frameon=False);ax.grid(axis="y",alpha=.15);fig.tight_layout();fig.savefig(chart_dir/"weekly.png",dpi=180);plt.close(fig)
fig,ax=plt.subplots(figsize=(7.5,2.3));ax.plot(f.week,f.actual,"o-",color=navy,label="Actual");ax.plot(f.week,f.forecast,"o--",color=teal,label="Forecast");ax.fill_between(f.week,f.lower_scenario,f.upper_scenario,color=teal,alpha=.17,label="Illustrative scenario");ax.set_ylabel("Night orders");ax.set_xlabel("Week");ax.set_xticks(f.week);ax.grid(axis="y",alpha=.15);ax.legend(frameon=False,ncol=3,loc="upper right");fig.tight_layout();fig.savefig(chart_dir/"forecast.png",dpi=180);plt.close(fig)
styles=getSampleStyleSheet()
styles.add(ParagraphStyle("Kicker",fontName="Helvetica-Bold",fontSize=10,leading=13,textColor=colors.HexColor(teal),spaceAfter=8))
styles.add(ParagraphStyle("TitleX",fontName="Helvetica-Bold",fontSize=24,leading=28,textColor=colors.HexColor(navy),spaceAfter=9))
styles.add(ParagraphStyle("H2X",fontName="Helvetica-Bold",fontSize=13,leading=16,textColor=colors.HexColor(navy),spaceBefore=9,spaceAfter=5))
styles.add(ParagraphStyle("BodyX",fontName="Helvetica",fontSize=10,leading=14,textColor=colors.HexColor(ink),spaceAfter=6))
styles.add(ParagraphStyle("SmallX",fontName="Helvetica",fontSize=8.5,leading=11,textColor=colors.HexColor(ink),spaceAfter=5))
styles.add(ParagraphStyle("TableX",fontName="Helvetica",fontSize=8.6,leading=11,textColor=colors.HexColor(ink)))
styles.add(ParagraphStyle("THX",fontName="Helvetica-Bold",fontSize=8.5,leading=11,textColor=colors.white))
styles.add(ParagraphStyle("CodeX",fontName="Courier",fontSize=8.3,leading=10.8,leftIndent=7,rightIndent=7,textColor=colors.HexColor(navy),backColor=colors.HexColor("#EDF3F6"),spaceAfter=5))
story=[]
def para(t,style="BodyX"): return Paragraph(t,styles[style])
def add(t,style="BodyX"): story.append(para(t,style))
def heading(t): add(t,"H2X")
def page(k,t):
    if story: story.append(PageBreak())
    add(k,"Kicker");add(t,"TitleX")
def table(rows,widths):
    vals=[[para(html.escape(str(v)),"THX" if i==0 else "TableX") for v in r] for i,r in enumerate(rows)]
    tab=Table(vals,colWidths=widths,repeatRows=1,hAlign="LEFT")
    tab.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor(navy)),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F0F5F7")]),("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),7),("RIGHTPADDING",(0,0),(-1,-1),7),("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),("LINEBELOW",(0,0),(-1,0),.8,colors.HexColor(teal))]))
    story.append(tab); story.append(Spacer(1,7))
def img(name,h):
    story.append(Image(str(chart_dir/name),width=500,height=h))
def money(x): return f"{x:,.2f}"
def qresult(q):
    return json.loads(a.loc[a.question.eq(q),"answer"].iloc[0])
titles={1:"Delivered orders after cleaning (16 weeks)",2:"Net GMV by city since launch, ranked",3:"Night share of delivered orders",4:"Average order value by hour band",5:"On-time delivery by hour band",6:"Contribution margin per order by hour band",7:"Worst night contribution margin city",8:"Night repeat rate",9:"Refunded GMV as a percentage of GMV",10:"Duplicate order rows removed",11:"Raw rows stamped in UTC",12:"Night orders per assigned user and lift"}
def human(q):
    rs=qresult(q)
    if q==2: return " | ".join(f"{x['city']}: INR {x['net_gmv_inr']:,.2f}" for x in rs)
    return " | ".join(", ".join(f"{k.replace('_',' ')}: {v:,.4f}".rstrip("0").rstrip(".") if isinstance(v,float) else f"{k.replace('_',' ')}: {v:,}" if isinstance(v,int) else f"{k.replace('_',' ')}: {v}" for k,v in x.items()) for x in rs)
def query(q):
    sql=a.loc[a.question.eq(q),"query"].iloc[0]
    # Paragraph monospace rendered with explicit wrapped source lines (same SQL whitespace).
    lines=[]
    for line in sql.splitlines(): lines.extend(textwrap.wrap(line,width=87,replace_whitespace=False,break_long_words=False) or [""])
    return para("<br/>".join(html.escape(x).replace(" ","&nbsp;") for x in lines),"CodeX")
def qblock(q):
    story.append(KeepTogether([para(f"Q{q}. {titles[q]}","H2X"),para(html.escape(human(q)),"SmallX"),query(q)]))

page("CFO MEMO  /  DECISION  /  21 DEC 2026","Keep a targeted night pilot. End blanket free delivery.")
add("Decision owner: CFO and Growth | Analysis window: 28 September to 22 November 2026 (IST) | Dataset: Zippto Night Owl v1.1","SmallX")
table([["Night orders","Night CM/order","Night total CM"],[f"{s['Night']['orders']:,}",f"INR {s['Night']['cm_per_order']:,.2f}",f"INR {s['Night']['cm']:,.0f}"]],[165,165,170])
heading("Decision")
add("Do not roll out free delivery across all four cities. Keep a paid, capacity-controlled pilot in Bengaluru, which is close to break-even, and test smaller operating footprints in Mumbai. Review whether to pause or consolidate night shifts in Gurugram and Hyderabad.")
heading("Three pieces of evidence")
add("<b>1. The unit economics are negative.</b> Night contribution is INR -21.52 per order versus INR +97.17 in the day. Night fixed cost was INR 2,060,800 across 896 enabled store-nights. Bengaluru loses INR 1.77/order; Hyderabad loses INR 52.14.")
add("<b>2. Growth exists but does not pay for the subsidy.</b> Free delivery raises night orders/user by 14.85% (95% CI 10.09% to 19.83%) while reducing variable contribution per assigned user by INR 12.48 (95% CI -14.16 to -10.80). No clear conversion or AOV improvement.")
add("<b>3. The novelty effect fades.</b> Night frequency lift is 36.57% in week 9 and -0.03% in week 16. The offer produces early frequency growth, but the data do not support a durable broad subsidy. Repeat usage is high (85.72%), not proof of incremental long-term loyalty.")
heading("Risks and next action")
add("The eight-week post-launch window is short, margin assumptions follow the supplied cost sheet, and refunds may be realized later. Reducing store coverage may affect delivery quality and demand. Randomize a paid vs targeted incentive pilot, track incremental variable CM/user and total store-level CM weekly, enforce on-time delivery guardrails, and predefine a stop rule: no scale-up without positive total CM and sustainable service.")
add("Fixed costs may be avoidable or committed in the short term. This is a decision on observed contribution, not a full-company profit or long-term LTV estimate. No causal conclusion from post-treatment night-user cohorts.","SmallX")

page("01  /  DATA QUALITY","From 340,249 rows to 316,981 delivered orders")
table([["Issue / check","Affected rows","Resolution / after"],["Exact-row duplicate","1,133","Insufficient by itself"],["Duplicate order ID","3,702","Normalize, verify, dedupe. 336,547 rows"],["Test orders","917 raw / 900 unique","Remove 900: 335,647 rows"],["City spelling","102,359 raw / 101,238 unique","Map by store_id; 0 noncanonical cities"],["UTC timestamps","102,224 raw / 101,137 unique","Add 5h30; 0 UTC strings remain"],["Cancelled orders","8,661 unique","Exclude from delivered population"],["Negative refund rows","10,005 unique","Join parent order ID; 0 unmatched"],["Missing promo code","280,899 raw","Blank means no recorded promo, preserve"],["Missing delivered minutes","18,921 raw","Non-delivered rows; 0 on cleaned orders"],["Final delivered orders","316,981","0 duplicate IDs and test orders"]],[150,115,235])
heading("Why time-zone normalization matters")
add(f"UTC and IST are mixed. Converting explicit UTC records changed {audit['raw_night_band_changed_by_ist_conversion']:,} raw rows' night/day classification and moved {audit['raw_utc_rows_crossing_calendar_date']:,} raw rows to a different calendar date. A naive timestamp parser would bias midnight volume and launch cutoffs.")
heading("Reconciliation")
add("340,249 - 3,702 duplicates - 900 test - 8,661 cancelled - 10,005 linked refund records = 316,981 delivered orders. Refund records transfer amounts rather than becoming orders. Original order placement time determines its city, week and time band.")
add("Input checks: store IDs and assignment IDs are unique; all delivered customer IDs map to an assignment; all refund parent IDs match a delivered order; all cleaned delivery times are populated. Source files: orders.csv, stores.csv, riders.csv, customers.csv, experiment_assignment.csv, cost_sheet.json, cost_rider_by_hour.csv.","SmallX")

page("02  /  UNIT ECONOMICS","Night stores erase the variable contribution")
add("Net revenue = 22% x (gross GMV - discount) + delivery fee. Contribution = net revenue - rider cost - packaging - night store cost. Net GMV is separately calculated as GMV minus linked refunds, as requested by the brief.")
rows=[["Component (INR)","Day","Night"]]
for lab,key in [("Gross GMV","gmv"),("Linked refunds","refund_gmv"),("Net GMV","net_gmv"),("Net revenue","net_revenue"),("Rider cost","rider_cost"),("Packaging","packaging_cost"),("Night store cost","fixed_cost"),("Total contribution","cm"),("CM / order","cm_per_order")]:
    rows.append([lab,money(s["Day"][key]),money(s["Night"][key])])
table(rows,[170,165,165])
img("city.png",160)
add("All 16 enabled stores x 56 nights x INR 2,300 = INR 2,060,800. Calendar includes empty store-nights (zero in this dataset). Fixed cost is allocated once across a store-night's orders; city/band totals use the full calendar. Week and group filters use allocated costs. The city's contribution is divided by delivered orders, not by stores.","SmallX")
add("Refund-adjusted sensitivity: if goods revenue uses net GMV rather than gross GMV per the cost-sheet definition, night margin is INR -24.36 and day is INR 94.88. The decision is unchanged. The hour-level city economics file includes all 24 IST hours.","SmallX")

page("03  /  ANSWER TABLE  /  Q1-Q5","Business metrics and SQL evidence")
for q in range(1,6): qblock(q)
page("03  /  ANSWER TABLE  /  Q6-Q11","Contribution, retention and cleaning")
for q in range(6,12): qblock(q)
page("03  /  ANSWER TABLE  /  Q12","Experiment frequency and SQL evidence")
qblock(12)
heading("Views and query provenance")
add("orders_clean is one delivered row per original order. launch_orders filters placed_ist >= '2026-09-28 00:00:00'. city_band_margin aggregates costs by city and band, using the complete enabled store-night calendar. assignment contains all uniquely assigned users. audit contains measured quality counts. Run clean.py to create these SQLite tables and views; answers.sql is the authoritative query source.")
heading("Interpretation")
add("The frequency denominator is all assigned users, not purchasers. A left join on night orders preserves customers with no night orders. Relative lift = (0.746706 / 0.650129 - 1) x 100, calculated before rounding.")

page("04  /  EXPERIMENT","Frequency rises, contribution declines")
add(f"Free users: {b['free_users']:,} | Control: {b['control_users']:,} | SRM p={b['srm_p']:.3f}. Randomization checks: city balance p={b['city_balance_p']:.3f}; baseline order frequency p={b['baseline_orders']['p_value']:.3f}. Signup age differs by {b['signup_age']['difference']:.2f} days (p={b['signup_age']['p_value']:.4f}, standardized difference {b['signup_age_smd']:.3f}); small imbalance, checked by adjusted regression. All treated night orders had zero fee; all control orders paid INR 25.", "SmallX")
short=["Conversion (%)","Night orders/user","Night AOV (INR)","Variable CM/user (INR)","Full night CM/user (INR)","Full night CM/order (INR)","Day orders/user","All post-launch CM/user (INR)"]
rows=[["Metric","Free","Control","Diff","95% CI (diff)","p-value"]]
for i,r in enumerate(e.itertuples()):
    rows.append([short[i],f"{r.free:.3f}",f"{r.control:.3f}",f"{r.difference:.3f}",f"[{r.ci_low:.3f}, {r.ci_high:.3f}]",f"{r.p_value:.2g}"])
table(rows,[135,65,65,65,110,60])
heading("Inference and robustness")
add("User-level Welch tests use each randomized user once, including zeros. Conversion is binary, shown in percentage points. Order-weighted AOV and CM/order use a ratio-of-sums with user-clustered delta-method standard errors. Relative frequency lift is 14.85% (95% CI 10.09% to 19.83%).")
adj=b["covariate_adjusted_sensitivity"]
add(f"Adjusted sensitivity (city, pre-launch orders, signup age; HC1 robust OLS): frequency difference {adj[0]['difference']:.4f}, 95% CI [{adj[0]['ci_low']:.4f}, {adj[0]['ci_high']:.4f}]; variable CM/user difference INR {adj[1]['difference']:.2f}, CI [{adj[1]['ci_low']:.2f}, {adj[1]['ci_high']:.2f}].")
add("Primary business readout: frequency increase and negative incremental variable margin. Full-margin estimates condition on realized fixed-cost allocation; shared cost means its uncertainty is approximate. AOV is a post-treatment ratio; no significant difference does not prove equality. All p-values are two-sided; secondary and weekly tests are exploratory without multiplicity adjustment.","SmallX")

page("05  /  NOVELTY AND BONUS","Demand fades after launch")
img("weekly.png",166)
add(f"Treatment lift falls from {w.iloc[0].lift_pct:.2f}% in week 9 to {w.iloc[-1].lift_pct:.2f}% in week 16. Late-minus-early difference in the treatment effect is {b['novelty_contrast']['difference']:.4f} orders/user/week (95% CI [{b['novelty_contrast']['ci_low']:.4f}, {b['novelty_contrast']['ci_high']:.4f}], p={b['novelty_contrast']['p_value']:.2g}). This supports a fading frequency response, not proof of mechanism.")
heading("Bonus 1: Daytime spillover")
table([["Post-night cohort","Users","Pre day orders/user","Post day orders/user","Change"],*[[("Night user" if r.night_user else "No night order"),f"{r.users:,}",f"{r.pre_day_orders_per_user:.3f}",f"{r.post_day_orders_per_user:.3f}",f"{r.change:+.3f}"] for r in bonus.itertuples()]],[110,75,105,115,95])
add("Day orders are nearly equal post-launch (3.439 vs 3.437). Night-user status is selected after treatment, so this is descriptive. Randomized day frequency difference is +0.0326 orders/user (p=0.275), with CI crossing zero.","SmallX")
heading("Bonus 2: Four-week demand forecast")
img("forecast.png",145)
add("Last-week baseline wins rolling-origin MAE (55 orders) versus recent-three-week mean and linear trend. Weeks 17-20 each forecast 3,538 night orders (14,152 total). Scenario 3,439-3,637 uses max absolute validation error; four held-out errors cannot establish a calibrated confidence interval.","SmallX")

page("06  /  DASHBOARD AND AI JUDGMENT","Reproducible delivery and limitations")
heading("Dashboard")
add("Streamlit app.py provides filters for city, day/night, week and experiment assignment; city-store-hour drill-down; orders, gross and net GMV, AOV, margin/order, night repeat rate and on-time rate; 12 SQL answers and audit; experiment and novelty; forecast and daytime cohort analysis.")
add("Ask the data is a bounded natural-language metric router over the filtered derived data. It supports queries such as 'compare night and day margin by city' and 'night orders in Mumbai week 9'. It deliberately refuses unsupported causal/forecast answers rather than fabricating SQL. It is deterministic, not an LLM chatbot.")
heading("Specific AI use and one corrected mistake")
add("AI assistance generated and debugged the cleaning, SQL, statistical analysis, dashboard code, report and tests. During the work, an exact-row duplicate diagnostic returned only 1,133 rows. Checking duplicate order IDs instead found 3,702; city spelling variants explained why exact-match deduplication was insufficient. This corrected the deduplication method. The code normalizes city/time, then asserts normalized rows for each duplicate ID agree before removing duplicates.")
add("Verification performed in this workspace: row reconciliation, UTC-vs-IST suffix checks, refund-key integrity, contribution fixed-cost sum, all 12 SQL query outputs and dashboard metric cross-check tests. Review the original CSVs, rerun scripts and repeat checks yourself before claiming independent verification or submitting.")
heading("Submission and outstanding checks")
add("Repository source, report, derived dashboard dataset and dependency list are packaged. No public GitHub or Streamlit deployment has been authenticated in this workspace. Streamlit dependencies could not be installed here; app syntax and analytics logic are tested, but browser rendering and live filters must be verified on the deployed app. Do not submit before public links open in an incognito window. Do not publish the raw source CSVs. The report uses only the supplied challenge dataset and cost sheet.")
heading("Reproduce")
add("Run python run_all.py /path/to/extracted/dataset. Run streamlit run app.py. Query answers are in artifacts/answer_table.csv and answers.sql; raw data and SQLite output are excluded from the public-ready repository. The dashboard data contains surrogate customer keys solely for distinct-customer metrics.","SmallX")

def footer(c,doc):
    W,H=A4;c.setStrokeColor(colors.HexColor("#CBDCE1"));c.line(47,38,W-47,38)
    c.setFont("Helvetica",8);c.setFillColor(colors.HexColor("#59717C"));c.drawString(47,25,"ZIPTTO NIGHT OWL  |  India AI Open  |  Analysis draft for candidate review")
    c.drawRightString(W-47,25,f"{doc.page}")
pdf=ROOT/"Zippto_Night_Owl_Report.pdf"
doc=SimpleDocTemplate(str(pdf),pagesize=A4,rightMargin=47,leftMargin=47,topMargin=42,bottomMargin=49,title="Zippto Night Owl | Decision report",author="Md Nafish Arshad - AI-assisted analysis draft")
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print(pdf)
