-- KPI queries, run with DuckDB on the cleaned "ads" table (one row = one ad).
-- Each query starts with a "-- name:" line so src/analysis.py can find it.
--
-- Two rules used everywhere:
--   1. Every rate is SUM divided by SUM, never an average of each ad's rate.
--   2. NULLIF(x, 0) turns 0 into NULL, so we never divide by zero.
--
-- The funnel:  impressions -> clicks -> enquiries -> purchases
--   enquiries = Total_Conversion, purchases = Approved_Conversion in the raw file.

-- name: overall
-- The whole funnel in one row, for all ads together.
SELECT
    COUNT(*)                                          AS ads,
    SUM(impressions)                                  AS impressions,
    SUM(clicks)                                       AS clicks,
    SUM(total_conversion)                             AS enquiries,
    SUM(approved_conversion)                          AS purchases,
    ROUND(SUM(spent), 2)                              AS spent,
    ROUND(100.0 * SUM(clicks) / SUM(impressions), 4)  AS ctr_pct,
    ROUND(SUM(spent) / NULLIF(SUM(clicks), 0), 3)     AS cpc,
    ROUND(1000.0 * SUM(spent) / SUM(impressions), 3)  AS cpm,
    ROUND(1.0 * SUM(clicks) / NULLIF(SUM(total_conversion), 0), 1) AS clicks_per_enquiry,
    ROUND(100.0 * SUM(approved_conversion) / NULLIF(SUM(total_conversion), 0), 1) AS enquiry_to_purchase_pct,
    ROUND(SUM(spent) / NULLIF(SUM(total_conversion), 0), 2) AS cost_per_enquiry,
    ROUND(SUM(spent) / NULLIF(SUM(approved_conversion), 0), 2) AS cost_per_purchase
FROM ads;

-- name: funnel_by_age
-- Same funnel, one row per age group. Where do older groups lose people?
SELECT
    age,
    SUM(impressions)                                  AS impressions,
    SUM(clicks)                                       AS clicks,
    SUM(total_conversion)                             AS enquiries,
    SUM(approved_conversion)                          AS purchases,
    ROUND(SUM(spent), 2)                              AS spent,
    ROUND(100.0 * SUM(clicks) / SUM(impressions), 4)  AS ctr_pct,
    ROUND(1.0 * SUM(clicks) / NULLIF(SUM(total_conversion), 0), 1) AS clicks_per_enquiry,
    ROUND(100.0 * SUM(approved_conversion) / NULLIF(SUM(total_conversion), 0), 1) AS enquiry_to_purchase_pct,
    ROUND(SUM(spent) / NULLIF(SUM(approved_conversion), 0), 2) AS cost_per_purchase
FROM ads
GROUP BY age
ORDER BY age;

-- name: funnel_by_gender
-- Same funnel, one row per gender.
SELECT
    gender,
    SUM(impressions)                                  AS impressions,
    SUM(clicks)                                       AS clicks,
    SUM(total_conversion)                             AS enquiries,
    SUM(approved_conversion)                          AS purchases,
    ROUND(SUM(spent), 2)                              AS spent,
    ROUND(100.0 * SUM(clicks) / SUM(impressions), 4)  AS ctr_pct,
    ROUND(1.0 * SUM(clicks) / NULLIF(SUM(total_conversion), 0), 1) AS clicks_per_enquiry,
    ROUND(100.0 * SUM(approved_conversion) / NULLIF(SUM(total_conversion), 0), 1) AS enquiry_to_purchase_pct,
    ROUND(SUM(spent) / NULLIF(SUM(approved_conversion), 0), 2) AS cost_per_purchase
FROM ads
GROUP BY gender
ORDER BY gender;

-- name: funnel_by_age_gender
-- Same funnel, one row per age group and gender together.
SELECT
    age,
    gender,
    SUM(impressions)                                  AS impressions,
    SUM(clicks)                                       AS clicks,
    SUM(total_conversion)                             AS enquiries,
    SUM(approved_conversion)                          AS purchases,
    ROUND(SUM(spent), 2)                              AS spent,
    ROUND(100.0 * SUM(clicks) / SUM(impressions), 4)  AS ctr_pct,
    ROUND(1.0 * SUM(clicks) / NULLIF(SUM(total_conversion), 0), 1) AS clicks_per_enquiry,
    ROUND(100.0 * SUM(approved_conversion) / NULLIF(SUM(total_conversion), 0), 1) AS enquiry_to_purchase_pct,
    ROUND(SUM(spent) / NULLIF(SUM(approved_conversion), 0), 2) AS cost_per_purchase
FROM ads
GROUP BY age, gender
ORDER BY age, gender;

-- name: funnel_by_age_campaign_c
-- Check: is the age gap still there inside one campaign?
-- If yes, it is not just caused by mixing three different campaigns.
SELECT
    age,
    SUM(clicks)                                       AS clicks,
    SUM(total_conversion)                             AS enquiries,
    SUM(approved_conversion)                          AS purchases,
    ROUND(1.0 * SUM(clicks) / NULLIF(SUM(total_conversion), 0), 1) AS clicks_per_enquiry,
    ROUND(100.0 * SUM(approved_conversion) / NULLIF(SUM(total_conversion), 0), 1) AS enquiry_to_purchase_pct,
    ROUND(SUM(spent) / NULLIF(SUM(approved_conversion), 0), 2) AS cost_per_purchase
FROM ads
WHERE campaign_id = 1178
GROUP BY age
ORDER BY age;

-- name: by_campaign
-- One row per campaign, with its share of the total spend.
SELECT
    campaign,
    COUNT(*)                                          AS ads,
    SUM(impressions)                                  AS impressions,
    SUM(clicks)                                       AS clicks,
    ROUND(SUM(spent), 2)                              AS spent,
    SUM(approved_conversion)                          AS purchases,
    ROUND(100.0 * SUM(clicks) / SUM(impressions), 4)  AS ctr_pct,
    ROUND(SUM(spent) / NULLIF(SUM(clicks), 0), 3)     AS cpc,
    ROUND(SUM(spent) / NULLIF(SUM(approved_conversion), 0), 2) AS cost_per_purchase,
    ROUND(100.0 * SUM(spent) / (SELECT SUM(spent) FROM ads), 1) AS share_of_spend_pct
FROM ads
GROUP BY campaign
ORDER BY spent DESC;

-- name: by_interest
-- Interests with at least 10 purchases, so a single lucky ad cannot top the list.
SELECT
    interest,
    COUNT(*)                                          AS ads,
    ROUND(SUM(spent), 2)                              AS spent,
    SUM(approved_conversion)                          AS purchases,
    ROUND(100.0 * SUM(clicks) / SUM(impressions), 4)  AS ctr_pct,
    ROUND(SUM(spent) / NULLIF(SUM(approved_conversion), 0), 2) AS cost_per_purchase
FROM ads
GROUP BY interest
HAVING SUM(approved_conversion) >= 10
ORDER BY cost_per_purchase;

-- name: no_purchase_ads
-- Ads that spent money but had no purchase. Most still brought enquiries,
-- so this spend is not all wasted. FILTER counts only the rows that match.
SELECT
    COUNT(*)                                          AS ads,
    ROUND(SUM(spent), 2)                              AS spent,
    ROUND(100.0 * SUM(spent) / (SELECT SUM(spent) FROM ads), 1) AS share_of_spend_pct,
    SUM(total_conversion)                             AS enquiries,
    COUNT(*) FILTER (WHERE total_conversion > 0)      AS ads_with_enquiry,
    COUNT(*) FILTER (WHERE total_conversion = 0)      AS ads_without_enquiry,
    ROUND(SUM(spent) FILTER (WHERE total_conversion = 0), 2) AS spent_without_enquiry
FROM ads
WHERE spent > 0 AND approved_conversion = 0;
