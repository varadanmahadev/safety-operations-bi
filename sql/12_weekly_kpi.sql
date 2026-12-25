SELECT week_start, cases, ROUND(automation_pct, 1) AS automation_pct, ROUND(human_sla_pct, 1) AS human_sla_pct, ROUND(accuracy_pct, 1) AS accuracy_pct,
       ROUND(auto_precision_pct, 1) AS auto_precision_pct, ROUND(overturns_per_1000_removals, 1) AS overturns_per_1000 FROM v_weekly_kpi ORDER BY week_start;
