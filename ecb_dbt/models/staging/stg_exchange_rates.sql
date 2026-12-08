-- Staging: clean the raw exchange rates. One row per day and currency.
-- Types are set explicitly so the next models do not depend on CSV type guessing.
SELECT
    CAST(date AS DATE)       AS rate_date,
    UPPER(TRIM(currency))    AS currency,
    CAST(rate AS DOUBLE)     AS rate,
    currency || '_' || CAST(date AS VARCHAR) AS rate_id   -- unique key, tested in schema.yml
FROM {{ source('raw', 'raw_exchange_rates') }}
WHERE rate IS NOT NULL
