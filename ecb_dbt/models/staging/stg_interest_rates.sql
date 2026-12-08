-- Staging: clean the ECB deposit facility rate. One row per day.
SELECT
    CAST(date AS DATE)           AS rate_date,
    CAST(deposit_rate AS DOUBLE) AS deposit_rate
FROM {{ source('raw', 'raw_interest_rates') }}
WHERE deposit_rate IS NOT NULL
