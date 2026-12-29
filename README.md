# Facebook Ads Campaign Performance Analysis

## The problem

An advertiser ran 1,143 Facebook ads in three campaigns and spent 58,705. Which audiences turn that money into purchases, and where do the others drop off?

I follow each audience through the funnel: **impressions → clicks → enquiries → purchases**.

![Clicks per enquiry and enquiry-to-purchase rate by age group](reports/figures/funnel_by_age.png)

## Three findings

1. **Older audiences drop off between the click and the enquiry.** Ages 30-34 needed 6.6 clicks per enquiry; ages 45-49 needed 20.3. After an enquiry the two groups are close: 34.5% against 30.4% became purchases. The result is a cost per purchase of 30.88 against 99.76. The same pattern shows inside the biggest campaign alone (7.8 against 23.3 clicks per enquiry).
2. **The people who click most are not the cheapest buyers.** Women clicked 43.4% more often than men (0.0208% against 0.0145%, two-proportion z-test, p < 0.001). But a purchase from women cost 69.70, against 41.44 from men.
3. **A quarter of the spend had no purchase, but it was not all wasted.** 423 ads spent 14,754 (25.1%) without a purchase. 418 of them still brought at least one enquiry. Only 5 ads, with 235 of spend, brought neither.

## Advice

- **Find out why older clicks do not become enquiries.** The data cannot say why. I would test three things: the audience, the ad message, and the landing page.
- **Try a small budget move in Campaign C.** Move 3,801 (6.8% of its spend) from women aged 40-49 to people aged 30-34. At today's cost per purchase, that is up to 68 more purchases (+7.8%) for the same spend. Test it on a small part of the budget first.

## Run it

```bash
pip install -r requirements.txt
python src/analysis.py
pytest -q
```

| Path | What it is |
|---|---|
| `sql/kpis.sql` | all the metrics, as commented SQL |
| `src/analysis.py` | loads and checks the data, runs the SQL in DuckDB, makes the charts and report |
| `tests/test_analysis.py` | the tests |
| `reports/` | result tables, charts and `report.html` |
| `powerbi/` | clean CSV, DAX measures and steps for a Power BI dashboard (not built yet) |

## Limits

- There are no sale values and no dates, so I cannot measure profit or trends.
- Some enquiries and purchases happen without a click, so clicks per enquiry is a guide, not an exact rate.
- The campaigns differ in size and probably in goal. Campaign C alone is 94.8% of the spend.
- The budget estimate assumes cost per purchase stays the same when spend goes up. It usually rises, so 68 is an upper bound.
- The z-test covers click-through rate only. It treats every impression as independent, but one person can see many ads. The other gaps are described, not tested.
- The source does not say which currency the spend is in.

## Data

"Sales Conversion Optimization" dataset, originally published on Kaggle, from an anonymous company's social media ad campaigns. The copy here comes from a public mirror on GitHub (mGalarnyk/Python_Tutorials). In this project, enquiries are `Total_Conversion` and purchases are `Approved_Conversion`.

## AI help

An AI assistant (Claude) helped write the code and text in this project.
