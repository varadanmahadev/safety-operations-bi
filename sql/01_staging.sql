-- raw files land here as they arrive, with no keys, so nothing is rejected before it is checked
DROP TABLE IF EXISTS stg_cases, stg_checks, stg_appeals, stg_staffing;
CREATE TABLE stg_cases (row_id INT AUTO_INCREMENT PRIMARY KEY, case_id BIGINT, created_at DATETIME, decided_at DATETIME, language VARCHAR(30), policy VARCHAR(40), severity VARCHAR(10),
  surface VARCHAR(15), source VARCHAR(20), model_version VARCHAR(8), model_score DECIMAL(5,4), route VARCHAR(15), decision VARCHAR(10), reviewer_id VARCHAR(10), INDEX (case_id));
CREATE TABLE stg_checks (case_id BIGINT, checked_at DATETIME, correct_decision VARCHAR(10));
CREATE TABLE stg_appeals (case_id BIGINT, appealed_at DATETIME, resolved_at DATETIME, outcome VARCHAR(12), creator_note VARCHAR(200));
CREATE TABLE stg_staffing (work_date DATE, language VARCHAR(30), capacity_cases DECIMAL(8,1));
