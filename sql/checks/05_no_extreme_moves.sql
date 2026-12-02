WITH daily AS (
    SELECT
        date,
        currency,
        rate,
        LAG(rate) OVER (PARTITION BY currency ORDER BY date) AS prev_rate
    FROM raw_exchange_rates
)
SELECT
    date,
    currency,
    prev_rate,
    rate,
    ROUND(100 * (rate - prev_rate) / prev_rate, 2) AS pct_change
FROM daily
WHERE prev_rate IS NOT NULL
  AND ABS(100 * (rate - prev_rate) / prev_rate) > 5;