-- precision: of automatic removals, how many were right. recall: of violations decided by the model, how many it removed
SELECT model_version, SUM(route = 'Auto remove' AND weight IS NOT NULL) AS checks_on_removals, ROUND(100 * AVG(IF(route = 'Auto remove', correct, NULL)), 1) AS precision_pct,
       ROUND(196 * SQRT(AVG(IF(route = 'Auto remove', correct, NULL)) * (1 - AVG(IF(route = 'Auto remove', correct, NULL))) / SUM(route = 'Auto remove' AND weight IS NOT NULL)), 1) AS precision_margin,
       ROUND(100 * SUM(IF(route = 'Auto remove', weight * correct, 0)) / SUM(IF(route <> 'Human review' AND correct_decision = 'Remove', weight, 0)), 1) AS recall_pct
FROM v_case GROUP BY model_version ORDER BY model_version;
