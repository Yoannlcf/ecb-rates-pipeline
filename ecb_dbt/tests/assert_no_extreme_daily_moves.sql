-- Singular test: same rule as sql/checks/05_no_extreme_moves.sql, written the dbt way.
-- A test returns the problematic rows: 0 rows = PASS.
SELECT rate_id, pct_change
FROM {{ ref('fct_daily_rates') }}
WHERE ABS(pct_change) > 5
