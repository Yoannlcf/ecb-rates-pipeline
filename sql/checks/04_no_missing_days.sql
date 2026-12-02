WITH dated AS (
    SELECT
        currency,
        date,
        LAG(date) OVER (PARTITION BY currency ORDER BY date) AS prev_date
    FROM raw_exchange_rates
)
SELECT currency, prev_date, date, date - prev_date AS gap_days
FROM dated
WHERE date - prev_date > 5;