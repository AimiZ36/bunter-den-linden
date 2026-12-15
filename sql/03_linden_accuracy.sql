SELECT Referenzjahr AS year, median_day, obs_median_day, forecast_day, err_normal, err_forecast
FROM bunter.forecast_accuracy
WHERE plant = 'large-leaved linden'
ORDER BY Referenzjahr;