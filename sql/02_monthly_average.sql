SELECT
    strftime(date, '%Y-%m') AS month,
    ROUND(AVG(rate), 4)     AS avg_rate
FROM raw_exchange_rates
WHERE currency = 'USD'
GROUP BY month
ORDER BY month DESC;