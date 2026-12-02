# Facebook Ads Campaign Performance Analysis

Which ads and audiences actually turn money into purchases, and where should the next rupee go?

This project analyses a public dataset of **1,143 Facebook ads** from one advertiser's three campaigns (213 million impressions, 38,165 clicks, 1,079 purchases). It works out the usual ad metrics, checks whether the differences between audiences are real or just noise, and turns that into a budget recommendation.

![Cost per purchase by audience](reports/figures/cost_per_purchase_by_segment.png)

## What I found

1. **The biggest campaign is the most expensive.** Campaign C took 94.8% of the spend but brought 80.8% of purchases. Its cost per purchase was 63.83, against 15.81 for Campaign B. Campaign B is much smaller, so its low cost may not hold at a bigger budget.
2. **The people who click most are not the ones who buy cheapest.** Women clicked 43% more often than men (CTR 0.0208% vs 0.0145%, two-proportion z-test p < 0.001). But in Campaign C, a purchase from women cost more than one from men in every age group.
3. **Older audiences cost about three times more per purchase.** In Campaign C, a purchase from the 45-49 group cost 112.71 against 37.43 from 30-34. The 95% bootstrap interval for the gap is 54.97 to 101.44, so it is not noise.
4. **A quarter of the budget bought nothing.** 423 ads spent 14,754 (25.1% of all spend) without a single purchase.
5. **Recommendation.** Move about 6.8% of Campaign C's budget (3,801) from women aged 40-49 to people aged 30-34. If each audience kept its current cost per purchase, that adds about 68 purchases (+7.8%) for the same total spend. This is an upper-bound estimate, so I would test it on a small split before rolling it out.

The full report with tables is in [`reports/report.html`](reports/report.html).

## How it works

```
data/raw/KAG_conversion_data.csv   public dataset (see Data below)
sql/kpis.sql                       KPI queries: CTR, CPC, CPM, cost per purchase by campaign, audience and interest
src/analysis.py                    loads + checks the data, runs the SQL in DuckDB, tests, budget model, charts, report
tests/test_analysis.py             9 pytest tests
reports/                           CSV tables, metrics.json, figures, report.html
```

- **Data checks first:** no duplicate ads, no negative values, no ad with more clicks than impressions or more purchases than enquiries. The pipeline stops if any check fails.
- **Metrics in SQL:** the KPI tables are plain SQL queries run with DuckDB, so they can be moved to any SQL database.
- **Is the difference real?** CTR between groups uses a two-proportion z-test. Cost per purchase is a ratio of two sums, so it uses a bootstrap (5,000 resamples of ads) for the confidence interval.
- **Budget model:** rank Campaign C's age-gender audiences by cost per purchase, then move 20% of the two most expensive audiences' spend to the two cheapest, keeping the total the same.

## Run it

```bash
pip install -r requirements.txt
python src/analysis.py
pytest -q
```

## Limitations

- Some purchases happen without a click (people who saw the ad and bought later), so purchases per click is not a clean rate. I use clicks/impressions and spend/purchases instead.
- The three campaigns differ a lot in size and probably in goal, so comparing them is a pointer, not proof.
- The budget model assumes cost per purchase stays the same when an audience gets more money. In practice it usually rises, so the real gain would be smaller.
- Spend is in the dataset's own currency units, which the source does not state.

## Data

"Sales Conversion Optimization" dataset, originally published on Kaggle, from an anonymous company's social media ad campaigns. The copy here comes from a public mirror on GitHub (mGalarnyk/Python_Tutorials). Columns: ad id, campaign id, age, gender, interest code, impressions, clicks, spend, total conversions (enquiries) and approved conversions (purchases).
