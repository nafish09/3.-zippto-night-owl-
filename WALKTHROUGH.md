# 20-minute walkthrough practice

Use these prompts to study the code and explain in your own words. Do not claim work or verification you did not personally perform.

1. Why does raw row count differ from actual orders? 340,249 raw minus 3,702 duplicates, 900 unique tests, 8,661 cancelled, 10,005 refund records = 316,981 delivered.
2. Why not drop exact duplicates? Only 1,133 exact duplicates; spelling differences obscure the rest. Map to store city, normalize times, verify duplicate IDs agree, dedupe.
3. Why does IST matter? UTC +05:30; 17,710 raw rows change night/day classification and 10,423 cross date. Night hours 0-3 and launch local midnight.
4. Refunds? Strip -R, invert negative GMV, aggregate by parent ID and left join original delivered order. Refund rate = refunds / gross GMV. Use parent order timestamp.
5. Net GMV vs net revenue? GMV less refunds vs 22% of (GMV - discount) plus fee. Subtract rider, packaging and store cost.
6. Why a store-night calendar? Fixed cost remains at zero orders. 16 enabled stores x 56 nights x 2,300 = 2,060,800. Zero empty nights in this dataset, but code supports them.
7. Which city? Bengaluru closest to break-even (-1.77), Hyderabad worst (-52.14).
8. Refund sensitivity? Day +94.88, night -24.36 if revenue adjusted by 22% of refunds. Decision same.
9. Denominator? All 42,000 assigned users. Free 21,098 / control 20,902; 0.746706 vs 0.650129 night orders/user, 14.855% lift.
10. Randomisation? SRM binomial p=.341, city chi-square p=.492, baseline order p=.826; signup age differs ~3 days (p=.0088, SMD -0.026). Adjusted OLS preserves results. No proof of perfect randomization.
11. Frequency inference? Absolute difference .0966/user (95% CI .0670-.1262, p=1.66e-10); variable CM/user difference -12.48 (CI -14.16 to -10.80).
12. Conversion vs frequency? Conversion share with >=1 night order; frequency is orders divided by all assigned users. Conversion diff .353 pp, not significant.
13. Why user-level? Assignment is customer-level; multiple orders correlate. Welch tests on one per-user outcome; order-weighted AOV uses ratio-of-sums and cluster delta method.
14. Novelty? Week 9 lift 36.57%; week 16 -0.03%. Within-user late minus early contrast between groups -0.0222/week, CI excludes zero.
15. Could be wrong? Short horizon, assignment error, interference, noncompliance, measurement errors, time zone, changes in supply, conditional cost allocation. Fee check is perfect in observed orders.
16. Recommendation? End blanket subsidy, pilot paid and targeted offers. Test store capacity and monitor contribution and on-time delivery.
17. How does dashboard filter? Filter by city/band/week/group. Sum additive components then compute ratios, not averages of averages. Night repeat uses filtered surrogate customer key and two or more orders.
18. Forecast? 3 models, 4 walk-forward folds; last-week wins MAE 55. Forecast 3,538/week for four weeks. Scenario range +/-99 not a confidence interval.
19. Daytime spillover? 3.439 vs 3.437 post-launch day orders/user by night user status (post-treatment, descriptive). Randomized day difference .0326/user, p=.275; little evidence.
20. AI use and error? AI helped generate code/documentation; exact duplicate check missed 2,569 duplicate IDs beyond exact rows. Normalization and validation fixed it. Rerun personally before claiming independent checks.
21. Ask data? Deterministic natural-language rule router, only supported metrics and filters; unsupported prompts rejected, no invented SQL or API key.

Practice: show clean.py and SQL Q6/Q12, explain analyze.py inference, metrics.py, dashboard, and your actual work. Run tests and verify public dashboard in incognito.
