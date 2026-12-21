# Deployment checklist

## 1. GitHub
Create new public repo on GitHub, after brief unlock, named zippto-night-owl. Review/publish only challenge-derived outputs allowed to share. Do not publish raw CSVs. Do not fake or backdate commits. From the extracted project folder:

    git init
    git add .
    git status
    git commit -m "Build reproducible analysis and dashboard"
    git branch -M main
    git remote add origin https://github.com/YOUR_USERNAME/zippto-night-owl.git
    git push -u origin main

Replace YOUR_USERNAME. Authenticate if prompted. Make genuine commits on later days as you verify, improve and test your work.

## 2. Streamlit
1. Open https://share.streamlit.io/ and sign in with your GitHub account.
2. Create app from the new public repo, main branch, app.py.
3. Deploy. Inspect logs if dependency installation fails.
4. Open in incognito. Check all city, week, band and group filters and the drill-down.
5. Verify default 173,726 orders; night 29,343, CM -21.52/order, repeat 85.72%.
6. Test experiment, answer, forecast and ask-data tabs.

## 3. Report
After pushing, open Zippto_Night_Owl_Report.pdf in GitHub, copy its public file URL and test it in incognito. Or upload PDF to a public Drive share.

## 4. Submission
Use your real public repository, live dashboard and PDF links. Suggested 3 lines, adapt after verification:
I analysed cleaned Zippto orders to compare midnight delivery profitability and the free-delivery A/B experiment.
The Python/SQLite pipeline and Streamlit dashboard cover cleaning, 12 SQL answers, margin, experimentation and forecasting.
Next I would test targeted paid incentives and store capacity while monitoring contribution and on-time delivery.

## 5. Final check
Understand each line. Rerun the raw-data pipeline. Show your actual changes and verification in the walkthrough. Disclose AI assistance honestly. Submit only after the three links open without login. No published links have been created or fabricated by this package.
