SELECT
    currency,
    COUNT(*)            AS nb_days,
    MIN(date)           AS first_date,
    MAX(date)           AS last_date,
    ROUND(AVG(rate), 4) AS avg_rate
FROM raw_exchange_rates
GROUP BY currency
ORDER BY currency;