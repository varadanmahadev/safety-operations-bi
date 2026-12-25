-- one place for every definition, so each report gives the same number
CREATE OR REPLACE VIEW v_case AS
SELECT f.*, d.week_start, d.month_start, l.language, p.policy, q.correct, q.result, q.weight, q.correct_decision,
       a.case_id IS NOT NULL AND a.within_7_days AS appealed, COALESCE(a.outcome = 'Overturned' AND a.within_7_days, 0) AS overturned,
       a.outcome IS NOT NULL AND a.within_7_days AS appeal_settled, f.date_id <= '2026-11-15' AS mature   -- appeals need up to 14 days to arrive and settle
FROM fact_case f JOIN dim_date d USING (date_id) JOIN dim_language l USING (language_id) JOIN dim_policy p USING (policy_id) LEFT JOIN fact_check q USING (case_id) LEFT JOIN fact_appeal a USING (case_id);

CREATE OR REPLACE VIEW v_weekly_kpi AS
SELECT week_start, COUNT(*) AS cases, 100 * AVG(route <> 'Human review') AS automation_pct, 100 * AVG(IF(route = 'Human review', within_sla, NULL)) AS human_sla_pct,
       100 * SUM(weight * correct) / SUM(weight) AS accuracy_pct, 100 * AVG(IF(route = 'Auto remove', correct, NULL)) AS auto_precision_pct,
       1000 * SUM(IF(mature, overturned, NULL)) / SUM(IF(mature, decision = 'Remove', NULL)) AS overturns_per_1000_removals
FROM v_case GROUP BY week_start;
