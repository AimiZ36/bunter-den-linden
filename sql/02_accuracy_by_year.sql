SELECT
  Referenzjahr AS year,
  COUNT(*) AS n_plants,
  ROUND(AVG(median_day - obs_median_day), 1) AS days_earlier_than_normal,
  ROUND(AVG(err_normal), 1) AS calendar_error_days,
  ROUND(AVG(err_forecast), 1) AS forecast_error_days
FROM bunter.forecast_accuracy
GROUP BY Referenzjahr
ORDER BY Referenzjahr;
