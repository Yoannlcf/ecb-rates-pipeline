-- Staging: clean the three ECB key interest rates. One row per date.
SELECT
    CAST(date AS DATE)                    AS rate_date,
    CAST(deposit_rate AS DOUBLE)          AS deposit_rate,
    CAST(main_refinancing_rate AS DOUBLE) AS main_refinancing_rate,
    CAST(marginal_lending_rate AS DOUBLE) AS marginal_lending_rate
FROM {{ source('raw', 'raw_interest_rates') }}
WHERE deposit_rate IS NOT NULL
