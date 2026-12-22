-- From 28 June 2000 to 14 October 2008 the ECB used auctions: no fixed main refinancing rate.
SELECT *
FROM raw_interest_rates
WHERE date IS NULL
   OR deposit_rate IS NULL
   OR marginal_lending_rate IS NULL
   OR (main_refinancing_rate IS NULL AND date NOT BETWEEN '2000-06-28' AND '2008-10-14');
