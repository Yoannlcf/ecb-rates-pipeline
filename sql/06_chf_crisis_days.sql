WITH daily AS (
    SELECT
        date,
        currency,
        rate,
        LAG(rate) OVER (PARTITION BY currency ORDER BY date) AS prev_rate
    FROM raw_exchange_rates
),
returns AS (
    SELECT
        date,
        currency,
        prev_rate,
        rate,
        100 * (rate - prev_rate) / prev_rate AS pct_change
    FROM daily
    WHERE prev_rate IS NOT NULL
)
SELECT
    date,
    currency,
    prev_rate,
    rate,
    ROUND(pct_change, 2) AS pct_change
FROM returns
WHERE currency = 'CHF'
  AND date IN ('2024-08-05', '2025-04-03', '2025-04-04')
ORDER BY date;