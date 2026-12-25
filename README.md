# Safety Operations BI

I built this project to practise business intelligence for trust and safety teams, the people who keep harmful content off a video platform. It follows 204,525 moderation cases from raw files to a Power BI report, a weekly Excel pack, early warnings and a small web app.

**The data is simulated.** Real moderation data is private, so I wrote a simulator and hid three problems and four data faults in it. Then I tried to find them using only what an analyst would see. This is an independent project, not made by or for TikTok.

![Overview page](docs/screenshots/01-overview.png)

## What I found

| Problem | What the data showed | What I would do |
|---|---|---|
| **A scam wave on Spanish LIVE** | The review queue reached 522 cases. Only 21% of Spanish reviews were on time from 2 November | Add cover now. At its normal pace the team needs about 10 weeks to clear the queue |
| **A staff shortage in Italian reviews** | The team was back to full size on 26 October, but 351 of the 635 late reviews came after that date | Plan the catch-up work, not only the return to full staffing |
| **Model version 4.1 removed harmless posts** | German and Polish harassment cases explain the whole rise in overturned removals | Check each language and policy before a full release |

The last one was the most interesting to work out. The numbers showed where the problem was, and the appeal comments suggested why: 64% of the affected creators said they were joking with friends, against 13% elsewhere.

![Why overturns rose](docs/screenshots/04-why-overturns-rose.png)

## How I checked my answers

Because I made the data, I could compare my estimates with the truth at the end. I kept the answer file out of the analysis until then.

| Check | My estimate | True value |
|---|---|---|
| Share of decisions that were right | 95.6% | 95.5% |
| German and Polish harassment removals that were right, version 4.1 | 69%, from 29 checks | 64% |
| Wrong decisions in the web app's top 50 | 30 | 32 |

All four data faults were caught: a day loaded twice, language names typed in different ways, missing policies, and three days where decisions were logged an hour early.

## What is in it

**Power BI report.** Seven pages: overview, decision quality, review queues, why overturns rose, early warnings, smarter checking, and metric definitions. Open `powerbi/SafetyOperations.pbix`. The data is inside, so it needs no database. To use the side buttons in Power BI Desktop, hold Ctrl and click.

**Early warnings.** Daily alerts for sudden volume, rising overturns and missed review targets. I set the limits on the quiet weeks from June to August and tested them on September to November. They caught all three problems, after 0, 4 and 11 days. Six alerts were raised and two of them led nowhere.

**A model that picks what to check.** Quality checkers can only look at a small share of decisions. Checking the riskiest 10% finds 50% of the errors. The sampling in this data finds 11% with the same effort.

**Weekly Excel pack.** One command writes the scorecard, a 13-week trend, and tables by language and policy.

**Web app.** Replay any morning, move the automatic removal limit to see what it costs, and get a list of decisions to check first.

![Web app](docs/screenshots/app-morning-view.png)

## Run it

The web app needs no database:

```
pip install -r requirements.txt
streamlit run app.py
```

To rebuild everything you need MySQL 8 and an empty database called `safety_ops`. Set `MYSQL_USER` and `MYSQL_PASSWORD` first, then run these from the main folder:

```
pip install -r requirements-pipeline.txt
python src/simulate_data.py
python src/build_database.py
python src/alerts.py
python src/check_model.py
python src/export_app_data.py
python src/build_dashboard.py
python src/weekly_report.py
```

## Folders

| Folder | What it holds |
|---|---|
| [data](data) | Raw files, alert log and the small tables behind the web app |
| [sql](sql) | Cleaning, data model, KPI views and the investigation queries |
| [src](src) | Python for the simulator, alerts, model, Excel pack and report |
| [models](models) | The saved model and its test results |
| [powerbi](powerbi) | The report as one file and as a readable project |
| [reports](reports) | Two examples of the weekly Excel pack |
| [docs](docs) | Case study, metric definitions and screenshots |

## Limits

- I designed the problems, so I knew what kinds of things could go wrong. Real problems are messier and the alerts would need tuning again.
- The review targets (4, 12 and 24 hours) and the scorecard targets are my own choices.
- Some findings rest on few checks. The version 4.1 result has only 29, which is why I read it together with the appeals.
- The alert for rising overturns fired on a single day. It worked here, but only just.

**Varadan Venkatesan**, Dublin
