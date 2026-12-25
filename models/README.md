# Models

`check_model.joblib` ranks decisions by how likely they are to be wrong. I trained it on checks finished before 28 September and tested it on 4,749 later ones.

| | Errors found in the riskiest 10% | AUC |
|---|---|---|
| Gradient boosting (used) | 50% | 0.77 |
| Logistic regression | 47% | 0.75 |
| Sampling used in this data | 11% | |

The two models are close, so the simple one would also do the job.

`threshold_curve.csv` shows what happens when the automatic removal limit changes. Moving it from 80 to 90 sends 35% of cases to people instead of 22%, and precision hardly moves.
