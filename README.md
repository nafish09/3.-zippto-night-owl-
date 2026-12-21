# Zippto Night Owl
India AI Open Round 2 • Data Analyst (Gen AI) • Build

AI-assisted analysis draft for Md Nafish Arshad. Review and independently verify before submitting. Deployment-ready, not yet publicly deployed or live-tested.

## Decision
Retain a targeted paid night pilot; do not scale blanket free delivery. Night contribution is INR -21.52/order versus +97.17/day. The offer increases night frequency 14.855% but reduces variable contribution by INR 12.48 per assigned user.

## Files
- clean.py: city mapping, IST normalization, deduplication, refunds, exclusion of tests and cancellations, SQLite views.
- answers.sql: exact queries for all 12 business questions.
- analyze.py: unit economics, experiment inference, novelty, forecasting, daytime cohort.
- metrics.py and app.py: shared metric logic and Streamlit dashboard.
- dashboard_data/orders_analytics.csv.gz: derived data, surrogate customer key for repeat metrics only, no raw identifiers or exact timestamps.
- artifacts/: output tables, audit, experiment, forecast, validation.
- Zippto_Night_Owl_Report.pdf: CFO memo, 12 SQL answers, evidence, AI judgment.
- build_report.py: report generator.
- tests/: SQL and metric consistency tests.
- DEPLOY.md and WALKTHROUGH.md: deployment instructions and study guide.

## Run dashboard
Extract package. Open folder in VS Code terminal. Install dependencies and run:
    python -m pip install -r requirements.txt
    python -m streamlit run app.py

## Reproduce analysis
Extract original competition ZIP into data/. Do not publish raw data. Run:
    python run_all.py data

Creates private SQLite DB in output/, regenerates artifacts, report and tests. Test packaged derived data independently:
    python -m unittest discover -s tests -v
The direct SQL rerun test skips if the private DB is absent.

## Definitions
Night = hours 0 to 3 in IST. Launch >= 2026-09-28 00:00 IST. Only delivered orders count. Refunds link to original ID by stripping -R. AOV is gross GMV; net GMV subtracts refunds. Margin follows supplied cost sheet exactly: 22% of GMV less discount, plus delivery fee, less hour-specific rider cost, INR 7 packaging and INR 2,300 per enabled store-night. 896 store-nights cost INR 2,060,800. Empty store-nights are retained as cost-only rows; the current dataset has none. User-level experiment denominators include every assigned user. Primary incremental margin is variable margin per assigned user; full allocated cost is secondary. Welch tests and user-clustered ratio inference use all assigned users. Week-by-week tests are exploratory. Forecast scenario range is not a 95% prediction interval.

## Limitations and AI
Eight post-launch observations only. No causal claims based on selected night-user cohorts. AI assisted all code and report creation; an initial exact duplicate diagnostic found 1,133 vs 3,702 duplicate order IDs. Normalization and assertions fixed this. Independently rerun and inspect the code before submitting. Local workspace lacked Streamlit package access; syntax and core analytics tested, but UI/live deployment remains to verify.
