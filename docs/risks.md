# Risks

| Risk | What could happen | Control in the design | What is still open |
|---|---|---|---|
| Wrong number stated by the assistant | A bad decision | Numbers are compared with the query result; an invented number is replaced by the plain result | A right number with a misleading sentence around it is not caught |
| Prompt injection in a question | Role or rules talked around | Role and metric access are checked in code; the database connection is read-only | The word filter catches known phrases only. It is the weakest layer |
| Prompt injection in a document | Model follows text in a document | Documents have owners; the model is told to treat them as data; it has no tool that writes | A review step for new documents |
| Personal data in the warehouse | GDPR breach | Email replaced by a keyed code before storage; a test scans every table | The code is still personal data in law. Deletion is a written process, not automated |
| Source system changes a column | Wrong or missing data | Contract rejects unknown columns, load is reported | Sources must agree to the five-day notice |
| Load never starts | Old figures look current | An alarm on missing success, not only on failure | |
| Model cost grows | Budget overrun | Limit per question, monthly budget alert | No limit per user yet |
| Model is changed or withdrawn | Quality drops silently | Model ids are configuration; evaluations run in CI before a change | The evaluation set has 60 questions and was written by the builder |
| Vendor lock-in | Expensive to leave AWS | dbt, Parquet, Iceberg and MCP are open; only the gateway knows Bedrock | Step Functions and IAM would be rebuilt |

**EU AI Act:** this is an internal assistant that answers questions about store data. It probably falls in the low-risk group, where people must know they are talking to an AI. A lawyer must confirm this.
