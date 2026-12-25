-- the numbers show where overturns rose. the creators' own words suggest why
WITH x AS (SELECT IF(v.language IN ('German', 'Polish') AND v.policy = 'Harassment and bullying' AND v.model_version = 'v4.1', 'Problem group', 'Everyone else') AS grp, a.note_theme
           FROM fact_appeal a JOIN v_case v USING (case_id) WHERE a.outcome = 'Overturned')
SELECT note_theme, SUM(grp = 'Problem group') AS problem_group, ROUND(100 * SUM(grp = 'Problem group') / SUM(SUM(grp = 'Problem group')) OVER (), 1) AS problem_pct,
       SUM(grp = 'Everyone else') AS everyone_else, ROUND(100 * SUM(grp = 'Everyone else') / SUM(SUM(grp = 'Everyone else')) OVER (), 1) AS everyone_else_pct
FROM x GROUP BY note_theme ORDER BY problem_group DESC;
