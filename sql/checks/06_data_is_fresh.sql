SELECT MAX(date) AS last_date, current_date - MAX(date) AS days_old
FROM raw_exchange_rates
HAVING current_date - MAX(date) > 5;