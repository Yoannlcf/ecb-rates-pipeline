WITH fx_with_rate AS (
    SELECT
        fx.date,
        fx.rate AS eur_usd,
        ir.deposit_rate
    FROM raw_exchange_rates AS fx
    ASOF JOIN raw_interest_rates AS ir
        ON fx.date >= ir.date
    WHERE fx.currency = 'USD'
)
SELECT
    strftime(date, '%Y-%m') AS month,
    ROUND(AVG(eur_usd), 4)  AS avg_eur_usd,
    MIN(deposit_rate)       AS min_deposit_rate,
    MAX(deposit_rate)       AS max_deposit_rate
FROM fx_with_rate
GROUP BY month
ORDER BY month;