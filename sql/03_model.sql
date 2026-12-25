-- star schema: three facts sharing the same dimensions
DROP TABLE IF EXISTS fact_appeal, fact_check, fact_staffing, fact_case, dim_date, dim_language, dim_policy;
CREATE TABLE dim_language (language_id TINYINT AUTO_INCREMENT PRIMARY KEY, language VARCHAR(20) UNIQUE);
INSERT INTO dim_language (language) SELECT DISTINCT language FROM clean_cases ORDER BY language;

CREATE TABLE dim_policy (policy_id TINYINT AUTO_INCREMENT PRIMARY KEY, policy VARCHAR(40) UNIQUE);
INSERT INTO dim_policy (policy) SELECT DISTINCT policy FROM clean_cases ORDER BY policy;

CREATE TABLE dim_date (date_id DATE PRIMARY KEY, week_start DATE, month_start DATE, weekday VARCHAR(10), model_version VARCHAR(8));
INSERT INTO dim_date SELECT d, d - INTERVAL WEEKDAY(d) DAY, DATE_FORMAT(d, '%Y-%m-01'), DAYNAME(d), v FROM (SELECT DATE(created_at) AS d, MAX(model_version) AS v FROM clean_cases GROUP BY 1) x;

CREATE TABLE fact_case (
  case_id BIGINT PRIMARY KEY, date_id DATE NOT NULL, language_id TINYINT NOT NULL, policy_id TINYINT NOT NULL, surface VARCHAR(15), source VARCHAR(20), severity VARCHAR(10), model_version VARCHAR(8),
  model_score DECIMAL(5,4), route VARCHAR(15), decision VARCHAR(10), reviewer_id VARCHAR(10), created_at DATETIME, decided_at DATETIME, hours_to_decision DECIMAL(9,3), sla_hours TINYINT, within_sla TINYINT,
  FOREIGN KEY (date_id) REFERENCES dim_date (date_id), FOREIGN KEY (language_id) REFERENCES dim_language (language_id), FOREIGN KEY (policy_id) REFERENCES dim_policy (policy_id),
  INDEX (route, date_id), INDEX (decided_at));
-- targets: high severity 4 hours, medium 12, low 24. A case still open past its target counts as missed
INSERT INTO fact_case
SELECT case_id, DATE(created_at), language_id, policy_id, surface, source, severity, model_version, model_score, route, decision, reviewer_id, created_at, decided_at, hrs, sla,
       CASE WHEN hrs IS NOT NULL THEN hrs <= sla WHEN TIMESTAMPDIFF(HOUR, created_at, '2026-11-30') > sla THEN 0 END
FROM (SELECT c.*, TIMESTAMPDIFF(SECOND, created_at, decided_at) / 3600 AS hrs, CASE severity WHEN 'High' THEN 4 WHEN 'Medium' THEN 12 ELSE 24 END AS sla FROM clean_cases c) c
JOIN dim_language USING (language) JOIN dim_policy USING (policy);

-- checks are sampled at different rates per route, so each one carries a weight: decisions it stands for
CREATE TABLE fact_check AS
WITH pop AS (SELECT route, model_version, COUNT(*) AS decided FROM fact_case WHERE decision IS NOT NULL GROUP BY route, model_version),
     smp AS (SELECT f.route, f.model_version, COUNT(*) AS checked FROM stg_checks q JOIN fact_case f USING (case_id) GROUP BY f.route, f.model_version)
SELECT q.case_id, q.checked_at, q.correct_decision, f.decision = q.correct_decision AS correct,
       CASE WHEN f.decision = 'Remove' AND q.correct_decision = 'Keep' THEN 'Wrongly removed' WHEN f.decision = 'Keep' AND q.correct_decision = 'Remove' THEN 'Missed' ELSE 'Correct' END AS result, decided / checked AS weight
FROM stg_checks q JOIN fact_case f USING (case_id) JOIN pop USING (route, model_version) JOIN smp USING (route, model_version);
ALTER TABLE fact_check ADD PRIMARY KEY (case_id);

CREATE TABLE fact_appeal AS
SELECT a.case_id, a.appealed_at, a.resolved_at, a.outcome, a.creator_note,
       CASE WHEN a.creator_note REGEXP 'joke|joking|banter|teasing' THEN 'Joking with friends' WHEN a.creator_note REGEXP 'quot|repeated the insult' THEN 'Quoting someone else'
            WHEN a.creator_note REGEXP 'news|teacher|education|warning' THEN 'News or education' WHEN a.creator_note REGEXP 'my own|made this|small shop' THEN 'Says it is original' ELSE 'No clear reason' END AS note_theme,
       TIMESTAMPDIFF(SECOND, f.decided_at, a.appealed_at) <= 7 * 86400 AS within_7_days FROM stg_appeals a JOIN fact_case f USING (case_id);
ALTER TABLE fact_appeal ADD PRIMARY KEY (case_id);

CREATE TABLE fact_staffing AS SELECT work_date AS date_id, language_id, capacity_cases FROM stg_staffing JOIN dim_language USING (language);
