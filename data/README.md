# Data

All of it is simulated by `src/simulate_data.py`. No real people, posts or company data.

| File | What it holds |
|---|---|
| `raw_cases.csv.gz` | Every case, with the faults left in |
| `raw_quality_checks.csv` | Decisions looked at again by a quality checker |
| `raw_appeals.csv` | Appeals, results and what the creator wrote |
| `raw_staffing.csv` | How many reviews each team could complete each day |
| `alerts.csv` | Alerts raised by `src/alerts.py` |
| `app_*` | Small tables for the web app |
| `simulation_key.csv` | The right answer for every case. Used only at the end, to check my work and to score the alerts |
