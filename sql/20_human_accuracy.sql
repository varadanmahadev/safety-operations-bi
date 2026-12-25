SELECT policy, COUNT(correct) AS checks, ROUND(100 * AVG(correct), 1) AS accuracy_pct, ROUND(196 * SQRT(AVG(correct) * (1 - AVG(correct)) / COUNT(correct)), 1) AS margin,
       SUM(result = 'Wrongly removed') AS wrongly_removed, SUM(result = 'Missed') AS missed
FROM v_case WHERE route = 'Human review' AND correct IS NOT NULL GROUP BY policy HAVING checks >= 100 ORDER BY accuracy_pct;
