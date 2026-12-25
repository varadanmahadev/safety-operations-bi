-- was a slow queue caused by more work or by fewer people?
WITH d AS (SELECT week_start, language_id, COUNT(*) AS arrived FROM v_case WHERE route = 'Human review' GROUP BY 1, 2),
     s AS (SELECT week_start, language_id, SUM(capacity_cases) AS capacity FROM fact_staffing JOIN dim_date USING (date_id) GROUP BY 1, 2)
SELECT week_start, language, arrived, ROUND(capacity) AS capacity, ROUND(100 * arrived / capacity) AS load_pct,
       ROUND(100 * arrived / AVG(arrived) OVER w - 100) AS arrivals_vs_prior_4wk_pct, ROUND(100 * capacity / AVG(capacity) OVER w - 100) AS capacity_vs_prior_4wk_pct
FROM d JOIN s USING (week_start, language_id) JOIN dim_language USING (language_id)
WINDOW w AS (PARTITION BY language ORDER BY week_start ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING) ORDER BY language, week_start;
