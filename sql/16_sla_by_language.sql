SELECT week_start, language, COUNT(*) AS human_cases, ROUND(100 * AVG(within_sla), 1) AS sla_pct, ROUND(AVG(hours_to_decision), 1) AS avg_hours
FROM v_case WHERE route = 'Human review' GROUP BY week_start, language ORDER BY week_start, language;
