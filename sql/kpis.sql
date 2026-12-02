-- KPI queries run with DuckDB over the cleaned ads table.
-- Each query is named with a "-- name:" line so src/analysis.py can load it.

-- name: overall
SELECT
    COUNT(*)                                          AS ads,
    SUM(impressions)                                  AS impressions,
    SUM(clicks)                                       AS clicks,
    ROUND(SUM(spent), 2)                              AS spent,
    SUM(total_conversion)                             AS enquiries,
    SUM(approved_conversion)                          AS purchases,
    ROUND(100.0 * SUM(clicks) / SUM(impressions), 4)  AS ctr_pct,
    ROUND(SUM(spent) / NULLIF(SUM(clicks), 0), 3)     AS cpc,
    ROUND(1000.0 * SUM(spent) / SUM(impressions), 3)  AS cpm,
    ROUND(SUM(spent) / NULLIF(SUM(approved_conversion), 0), 2) AS cost_per_purchase
FROM ads;

-- name: by_campaign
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

-- name: by_age_gender
SELECT
    age,
    gender,
    SUM(impressions)                                  AS impressions,
    SUM(clicks)                                       AS clicks,
    ROUND(SUM(spent), 2)                              AS spent,
    SUM(approved_conversion)                          AS purchases,
    ROUND(100.0 * SUM(clicks) / SUM(impressions), 4)  AS ctr_pct,
    ROUND(SUM(spent) / NULLIF(SUM(approved_conversion), 0), 2) AS cost_per_purchase
FROM ads
GROUP BY age, gender
ORDER BY age, gender;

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

-- name: wasted_spend
-- Ads that spent money but produced no purchase.
SELECT
    COUNT(*)                                          AS ads,
    ROUND(SUM(spent), 2)                              AS spent,
    ROUND(100.0 * SUM(spent) / (SELECT SUM(spent) FROM ads), 1) AS share_of_spend_pct
FROM ads
WHERE spent > 0 AND approved_conversion = 0;
