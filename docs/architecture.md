# Architecture

## The problem, as a client would say it
"Google Analytics, the shop system and finance each show a different revenue. Every Monday we argue about the number."

| Question for the discovery workshop | Answer assumed for this demo |
|---|---|
| Who decides something with this number? | Finance (month end), marketing (weekly budget) |
| Which number is right by definition? | The order ledger: products sold, minus cancellations and refunds, no tax or shipping |
| How fresh must it be? | Yesterday, by 07:00 |
| What may never happen? | A wrong figure in a finance report. Customer emails in the reporting warehouse |
| How will we know it worked? | The gap is explained to the cent, by cause, every month |

## System context (C4 level 1)
![Context](diagrams/context.svg)

## Containers on AWS (C4 level 2)
![Containers](diagrams/containers.svg)

## Data model
![Star schema](diagrams/schema.svg)

- **Bronze** keeps each accepted row as it arrived, after the email is replaced by a keyed code.
- **Silver** holds one clean row per order, event and refund. The newest version of an order wins.
- **Gold** is a star schema. `dim_product` is a type 2 dimension, so a sale keeps the category it had on that day.
- The **semantic layer** (`metrics.yml`) is the only place where a metric is defined.

## One question to the assistant (UML sequence)
![Sequence](diagrams/sequence.svg)

## Opening an incident (BPMN)
![Approval](diagrams/approval.svg)

## Targets
| Quality | Target | How the design meets it |
|---|---|---|
| Correctness | Bridge equals ledger, difference 0.00 | A failed test stops the new version from being published |
| Freshness | Yesterday by 07:00 | Event starts the load; an alarm fires if no load succeeds |
| Recovery point (RPO) | 0 for accepted files | Raw files are versioned in S3 and can be loaded again |
| Recovery time (RTO) | 4 hours | Rebuild everything from raw files |
| Assistant response | 95% under 5 seconds | Small model plans, one metric query, one answer |
| Assistant cost | Under USD 0.05 per question | Stopped in the gateway |

These are design targets. Only the first one has been proven, on the local demo.

## What changes on AWS
The demo runs on one machine with DuckDB. `infra/template.yaml` describes the AWS version. It passes `cfn-lint` and has never been deployed. Before it can run:

1. Swap the dbt adapter from DuckDB to Athena, with Iceberg tables. The models use a few DuckDB-only functions (`from_json`, `arg_max`, `isodow`) that must be rewritten.
2. Write the two small Lambda handlers the template names (`aws_pipeline`, `aws_assistant`).
3. Keep the approval state in DynamoDB instead of memory.
4. Replace the stand-in vectors with a Bedrock embedding model, then run `evals/run.py` again.
5. Publish through an Iceberg branch, in place of swapping a file.
6. Put sign-in (OIDC) in front of the assistant and take the role from the token.

## Migration in four steps
| Step | Weeks | Result | Way back |
|---|---|---|---|
| 1. Agree on the definition and the contracts | 1 to 2 | Signed metric definitions, list of source owners | None needed |
| 2. Load orders and events, build the bridge | 3 to 6 | The gap explained, next to the old report | Old report is still the official one |
| 3. Run both for one month end | 7 to 10 | Finance signs off | Switch the dashboard source back |
| 4. Add the assistant for ten users | 11 to 14 | Measured on real questions, then wider | Turn it off; the dashboard does not depend on it |

The weeks are a planning assumption for a team of three.
