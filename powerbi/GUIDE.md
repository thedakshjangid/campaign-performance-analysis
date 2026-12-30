# Power BI dashboard: build guide

**Status: built.** Open `FacebookAdsDashboard.pbip` in Power BI Desktop, then click Home > Refresh. The steps below show how to build a similar page by hand.

- Data: `ads_clean.csv`. One row is one ad. `python src/analysis.py` creates it.
- You need Power BI Desktop. It is free and runs on Windows only. Install it from the Microsoft Store.
- Menu names can differ a little between versions.

## Step 1: Load the data

1. Open Power BI Desktop and start a blank report.
2. **Home > Get data > Text/CSV**. Pick `ads_clean.csv`.
3. In the preview, check that `age` shows text like `30-34` and `spent` shows decimals like `1.43`. Click **Load**.
4. On the right you now see a table called `ads_clean`. If it has another name, rename it to `ads_clean`, or the measures below will not work.
5. **File > Save** as `facebook_ads.pbix`.

## Step 2: Add the measures

Do this once for each measure:

1. Right-click the `ads_clean` table > **New measure**.
2. Delete the text in the formula bar, paste one measure, press **Enter**.
3. With the measure still selected, set its format in the **Measure tools** tab.

```dax
CTR = DIVIDE(SUM(ads_clean[clicks]), SUM(ads_clean[impressions]))
```
```dax
Cost per Click = DIVIDE(SUM(ads_clean[spent]), SUM(ads_clean[clicks]))
```
```dax
Cost per Enquiry = DIVIDE(SUM(ads_clean[spent]), SUM(ads_clean[enquiries]))
```
```dax
Cost per Purchase = DIVIDE(SUM(ads_clean[spent]), SUM(ads_clean[purchases]))
```
```dax
Enquiry to Purchase Rate = DIVIDE(SUM(ads_clean[purchases]), SUM(ads_clean[enquiries]))
```
```dax
Clicks per Enquiry = DIVIDE(SUM(ads_clean[clicks]), SUM(ads_clean[enquiries]))
```

| Measure | Format | Decimals |
|---|---|---|
| CTR | Percentage | 4 |
| Enquiry to Purchase Rate | Percentage | 1 |
| Clicks per Enquiry | Decimal number | 1 |
| The three cost measures | Decimal number | 2 |

**Why sum divided by sum?** An ad with 1 click and an ad with 400 clicks should not count the same. If you average each ad's own rate, they do. `DIVIDE` also returns blank, not an error, when the bottom number is 0.

## Step 3: Build the page

```
+--------------------------------------------------------------+
| Title: Facebook Ads: where do we lose buyers?                |
| Slicer: campaign            Slicer: gender                   |
+--------------------------------------------------------------+
| Cards: CTR | Cost per Click | Cost per Enquiry |             |
|        Cost per Purchase | Enquiry to Purchase Rate          |
+-------------------------------+------------------------------+
| Column chart:                 | Column chart:                |
| Clicks per Enquiry by age     | Enquiry to Purchase Rate     |
|                               | by age                       |
+-------------------------------+------------------------------+
| Column chart: Cost per        | Table: campaign, spent,      |
| Purchase by age and gender    | purchases, Cost per Purchase |
+-------------------------------+------------------------------+
```

For each visual, first click an empty part of the page, then click the visual's icon in the **Visualizations** pane, then drag the fields in.

1. **Title:** **Insert > Text box**. Type the title.
2. **Slicers:** click **Slicer**, drag in `campaign`. Make a second one with `gender`.
3. **Cards:** click **Card**, drag the first five measures into **Values**. If a number shows as K or M, go to **Format visual > Callout values > Values > Display units > None**.
4. **Clicks per Enquiry:** click **Clustered column chart**. X-axis: `age`. Y-axis: `Clicks per Enquiry`.
5. **Enquiry to Purchase Rate:** same chart type. X-axis: `age`. Y-axis: `Enquiry to Purchase Rate`.
6. **Cost per Purchase:** same chart type. X-axis: `age`. Y-axis: `Cost per Purchase`. Legend: `gender`.
7. **Table:** click **Table**, drag in `campaign`, `spent`, `purchases`, `Cost per Purchase`.
8. On the three charts: **Format visual > Data labels > On**. If the ages are out of order, use the chart's **...** menu > **Sort axis > age**, then **Sort ascending**.
9. Save.

## Step 4: Check your numbers

These come from the Python and SQL output. Your dashboard should match.

| Measure | No filter | Campaign C (1178) | Age 30-34 | Age 45-49 |
|---|---|---|---|---|
| CTR | 0.0179% | 0.0176% | 0.0139% | 0.0217% |
| Cost per Click | 1.54 | 1.54 | 1.61 | 1.50 |
| Cost per Enquiry | 17.99 | 20.86 | 10.66 | 30.34 |
| Cost per Purchase | 54.41 | 63.83 | 30.88 | 99.76 |
| Enquiry to Purchase Rate | 33.1% | 32.7% | 34.5% | 30.4% |
| Clicks per Enquiry | 11.7 | 13.5 | 6.6 | 20.3 |

If they do not match, check that no slicer is selected and that each formula is copied exactly.
