SELECT COUNT(*) AS cases, SUM(decision = 'Remove') AS removed, ROUND(100 * AVG(route <> 'Human review'), 1) AS automation_pct, ROUND(100 * AVG(IF(route = 'Human review', within_sla, NULL)), 1) AS human_sla_pct,
       COUNT(weight) AS checks, ROUND(100 * SUM(weight * correct) / SUM(weight), 1) AS accuracy_pct, SUM(appealed) AS appeals, ROUND(100 * SUM(appealed) / SUM(decision = 'Remove'), 1) AS appeal_pct,
       SUM(overturned) AS overturned, ROUND(100 * SUM(overturned) / SUM(appeal_settled), 1) AS overturn_pct, ROUND(1000 * SUM(mature AND overturned) / SUM(mature AND decision = 'Remove'), 1) AS overturns_per_1000, SUM(decision IS NULL) AS still_open
FROM v_case;
