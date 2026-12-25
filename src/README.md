# Python

Run in this order:

1. `simulate_data.py` makes the raw files
2. `build_database.py` loads and cleans them, and saves the query results
3. `alerts.py` looks for problems day by day
4. `check_model.py` trains the model that ranks decisions to check, and tests other removal limits
5. `export_app_data.py` saves the tables for the web app
6. `build_dashboard.py` writes the Power BI project, with helpers in `pbi.py`
7. `weekly_report.py` writes the Excel pack. Add a Monday date to get an older week

`config.py` reads the database login from environment variables.
