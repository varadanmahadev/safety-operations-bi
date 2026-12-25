-- same policy, same dates: did precision fall only where we think it did?
SELECT model_version, IF(language IN ('German', 'Polish'), 'German and Polish', 'Other languages') AS language_group, COUNT(correct) AS checks, ROUND(100 * AVG(correct), 1) AS precision_pct,
       SUM(correct = 0) AS wrong_in_sample, COUNT(*) AS auto_removals, ROUND(COUNT(*) * AVG(correct = 0)) AS estimated_wrong_removals
FROM v_case WHERE route = 'Auto remove' AND policy = 'Harassment and bullying' GROUP BY 1, 2 ORDER BY 2, 1;
