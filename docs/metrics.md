# Metric definitions

All of these live in `sql/04_kpi_views.sql`, so the Power BI report, Excel pack and web app give the same answer.

| Metric | Definition | Target |
|---|---|---|
| Human reviews on time | Reviews decided inside their target, divided by all reviews whose target has passed. A case still open past its target counts as late | 95% |
| Decision accuracy | Share of decisions a quality checker agreed with, weighted | 95% |
| Precision | Of the automatic removals that were checked, the share that were right | 97% |
| Overturned per 1,000 | Removals reversed on appeal, per 1,000 removals | 12 or fewer |
| Decided automatically | Cases the model decided without a person, divided by all cases | None |
| Load | Reviews that arrived, divided by reviews the team could complete | None |

Review targets are 4 hours for high severity, 12 for medium and 24 for low. I chose all the targets for this project.

## Two choices worth explaining

**Why accuracy is weighted.** People's decisions are checked more often than the model's. A plain average would count people's mistakes too heavily. Each check is therefore weighted by how many decisions it stands for.

**Why overturns stop on 15 November.** Appeals can take up to 14 days to arrive and be settled. A removal from yesterday always looks fine because nobody has had time to appeal. Leaving out the last 14 days stops the line from falling for no real reason.

## Keeping the report up to date

1. Put the new raw files in `data` and run `src/build_database.py`. It stops if a check that must be zero finds anything.
2. Read `sql/results/10_data_quality.csv`. A big jump in any row needs a look before the numbers go out.
3. Run the alerts, the report and the Excel pack.
4. If a definition changes, change it in the view first, then here, then on the last page of the report.
