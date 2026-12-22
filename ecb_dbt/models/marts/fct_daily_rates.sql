-- Mart: one row per day and currency, with everything the analyses need.
--   - daily % change, computed with LAG (window function)
--   - ECB key interest rates in effect that day, found with an ASOF JOIN
-- ref('...') points to another model: dbt builds them in the right order.
WITH rates AS (
    SELECT
        rate_id,
        rate_date,
        currency,
        rate,
        LAG(rate) OVER (PARTITION BY currency ORDER BY rate_date) AS prev_rate
    FROM {{ ref('stg_exchange_rates') }}
)
SELECT
    fx.rate_id,
    fx.rate_date,
    fx.currency,
    fx.rate,
    ROUND(100 * (fx.rate - fx.prev_rate) / fx.prev_rate, 4) AS pct_change,
    ir.deposit_rate,
    ir.main_refinancing_rate,
    ir.marginal_lending_rate
FROM rates AS fx
ASOF LEFT JOIN {{ ref('stg_interest_rates') }} AS ir
    ON fx.rate_date >= ir.rate_date
