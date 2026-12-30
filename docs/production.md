# From experiment to production: the data platform

Cases 1 and 2 share one platform. This page shows what changes when it leaves my machine.

## The design, step by step

1. Sources write daily files to a landing bucket. Nothing can overwrite them.
2. A file named \_SUCCESS sends an event, and Step Functions starts the load.
3. The ingest step checks the fingerprint and the contract. Broken rows go to quarantine with a reason.
4. dbt builds the clean and the business layer on a separate branch of the tables.
5. Tests compare the bridge with the ledger. Only a green run is published.
6. Athena serves the dashboard. The metric file gives each number one definition.

## Size, calculated

| Fact | Value |
| --- | --- |
| Orders a day | 40,000 |
| Raw data a day | about 87 MB |
| Raw data in 13 months | about 34 GB |
| Load window | before 07:00 |
| Cost without AI | about $12 a month |

## Next three steps

1. Agree on the definition of net revenue in writing
2. Move the dbt models from DuckDB to Athena and compare both results for one month
3. Run next to the old report until finance signs

## Review with the six pillars of the AWS Well-Architected Framework

| Pillar | Shown in this work | Needed for production |
| --- | --- | --- |
| **Operations** | Runbook, alarm if no load succeeds | On-call plan, dashboard for data quality |
| **Security** | Emails replaced before storage, read-only roles | Company sign-in, yearly access review |
| **Reliability** | Safe to repeat, publish after tests | Restore test every quarter |
| **Performance** | Column files, 1,000 times less data read | Compaction of small files |
| **Cost** | Pay per query, cost model in code | Budget by team |
| **Sustainability** | Nothing runs at night | Delete raw files after 13 months |

# From experiment to production: the assistant

The controls exist and are tested. The missing parts are sign-in, real users and a longer list of questions.

## The design, step by step

1. A person signs in. The role comes from the token.
2. A filter stops known attacks. It is the first layer, not the last.
3. The small model turns the question into a plan with four fields.
4. The metric layer checks the role and runs one fixed query, or the search finds a rule.
5. The larger model writes one to three sentences.
6. Code compares each number and source. If one is wrong, the plain result is shown.
7. The gateway logs model, tokens, time and cost.

## Size, calculated

| Fact | Value |
| --- | --- |
| Questions a day | 5,000 |
| Average load | 0.06 a second |
| Peak, ten times higher | 0.6 a second |
| At 5 seconds each | 3 at the same time |
| Model cost | about $568 a month |

## Next three steps

1. Collect 200 real questions from ten users
2. Test two hosted models with the same questions
3. Open it to one department, with a button for "wrong"

## Review with the six pillars of the AWS Well-Architected Framework

| Pillar | Shown in this work | Needed for production |
| --- | --- | --- |
| **Operations** | 40 fixed questions before each release | Weekly review of real questions |
| **Security** | Rights in code, model cannot write | Penetration test, sign-in |
| **Reliability** | Second model, then the plain result | Two regions only if the business needs it |
| **Performance** | Small model plans | Measure 95% of answers under 5 seconds |
| **Cost** | Budget for each question | Budget for each user |
| **Sustainability** | Smallest model that passes the test | Store repeated answers for a day |
