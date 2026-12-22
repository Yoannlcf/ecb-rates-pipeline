-- Mart: one row with the time (UTC) of the last successful build, shown on the dashboard.
-- It depends on the two other marts: if one of their tests fails, dbt skips this model
-- and the time does not change.
-- depends_on: {{ ref('fct_daily_rates') }}
-- depends_on: {{ ref('agg_yearly_volatility') }}
SELECT CAST('{{ run_started_at.strftime("%Y-%m-%d %H:%M:%S") }}' AS TIMESTAMP) AS built_at
