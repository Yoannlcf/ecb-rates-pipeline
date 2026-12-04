SELECT
    fx.date,
    fx.rate      AS eur_usd,
    ir.date      AS rate_set_on,
    ir.deposit_rate
FROM raw_exchange_rates AS fx
ASOF JOIN raw_interest_rates AS ir
    ON fx.date >= ir.date
WHERE fx.currency = 'USD'
  AND fx.date BETWEEN '2024-06-10' AND '2024-06-14'
ORDER BY fx.date;