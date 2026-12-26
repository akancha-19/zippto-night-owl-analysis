SELECT
  city_clean,
  period,
  COUNT(*) AS record_count,
  AVG(gmv) AS avg_gmv,
  AVG(cm_before_store) AS avg_cm_before_store
FROM zippto_launch_orders
GROUP BY city_clean, period;
