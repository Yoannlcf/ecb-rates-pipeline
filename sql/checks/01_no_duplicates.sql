SELECT date, currency, COUNT(*) AS nb_rows
FROM raw_exchange_rates
GROUP BY date, currency
HAVING COUNT(*) > 1;