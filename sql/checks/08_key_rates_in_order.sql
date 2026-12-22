-- Banks must not earn more on a deposit at the ECB than they pay for a loan:
-- deposit rate <= main refinancing rate <= marginal lending rate.
SELECT *
FROM raw_interest_rates
WHERE deposit_rate > main_refinancing_rate
   OR main_refinancing_rate > marginal_lending_rate
   OR deposit_rate > marginal_lending_rate;
