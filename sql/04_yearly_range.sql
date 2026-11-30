SELECT
    currency,
    strftime(date, '%Y')                                AS year,
    MIN(rate)                                           AS min_rate,
    MAX(rate)                                           AS max_rate,
    ROUND(MAX(rate) - MIN(rate), 4)                     AS gap,
    ROUND(100 * (MAX(rate) - MIN(rate)) / MIN(rate), 2) AS gap_pct
FROM raw_exchange_rates
GROUP BY currency, year
ORDER BY currency, year;