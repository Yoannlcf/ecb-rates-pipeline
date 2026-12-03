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
        100 * (rate - prev_rate) / prev_rate AS pct_change
    FROM daily
    WHERE prev_rate IS NOT NULL
)
SELECT
    currency,
    strftime(date, '%Y')                     AS year,
    ROUND(STDDEV(pct_change), 3)             AS daily_vol_pct,
    ROUND(STDDEV(pct_change) * SQRT(252), 2) AS annual_vol_pct
FROM returns
GROUP BY currency, year
ORDER BY currency, year;

