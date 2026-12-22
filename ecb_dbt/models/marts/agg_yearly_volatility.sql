-- Mart: annualised volatility per currency and year (same logic as sql/05_volatility.sql).
-- Daily volatility = standard deviation of the daily % changes; x SQRT(252) trading days = annual.
-- A standard deviation needs two values: a new year appears on its second trading day (HAVING).
SELECT
    currency,
    YEAR(rate_date)                          AS year,
    ROUND(STDDEV(pct_change), 3)             AS daily_vol_pct,
    ROUND(STDDEV(pct_change) * SQRT(252), 2) AS annual_vol_pct
FROM {{ ref('fct_daily_rates') }}
WHERE pct_change IS NOT NULL
GROUP BY currency, year
HAVING COUNT(*) >= 2
