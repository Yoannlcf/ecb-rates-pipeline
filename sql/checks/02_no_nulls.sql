SELECT *
FROM raw_exchange_rates
WHERE date IS NULL
   OR currency IS NULL
   OR rate IS NULL;