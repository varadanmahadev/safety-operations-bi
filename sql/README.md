# SQL

Written for MySQL 8. `src/build_database.py` runs the files in order.

- **01 to 04** load the raw files, clean them, build the star schema and define the KPIs
- **10** lists what the data checks found
- **11 to 13** give the headline numbers, the weekly view and the model's performance
- **14, 15 and 21** are the overturn investigation
- **16 to 19 and 22** look at queues, staffing and the scam wave
- **20** compares how accurate people are on each policy

The output of each query is saved in `results`.

The clock error was the trickiest part. Decisions logged an hour early only look wrong when a case was decided in under an hour. So I find the day and team first, then correct every human decision in it.
