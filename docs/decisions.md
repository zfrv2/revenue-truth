# Decisions

Each one says what was chosen, what was given up, and what would change the choice.

## 1. Batch once a day, not streaming
**Why:** finance decides monthly and marketing weekly. Nobody acts on the number within a minute.
**Given up:** live figures.
**Change it if:** a decision needs data within minutes, such as fraud or stock. Then add Kinesis for that one stream, not for everything.

## 2. A lakehouse on S3 with Athena, not a warehouse
**Why:** under 1 GB of new data a day. Pay per query costs a few dollars a month and nothing runs at night.
**Given up:** fast repeated queries with many users at once.
**Change it if:** dashboards need answers in under a second for many users, or Athena costs more than a small warehouse.

## 3. Reject bad rows, keep the good ones
**Why:** one broken row should not stop the day, and it must not reach a report.
**Given up:** completeness on the day. A total can be too low until the row is fixed, so the number of rejected rows is always shown.
**Change it if:** a file is only valid as a whole, such as a payment file with a control total. Then reject the file.

## 4. The assistant picks a metric. It does not write SQL
**Why:** generated SQL can be valid and wrong, and nobody notices. Here a number has one definition, and access is checked in code.
**Given up:** free questions. "Net revenue by category" is refused, with the reason.
**Change it if:** analysts need exploration. Give them a separate SQL tool with its own read-only role, and mark its answers as unofficial.

## 5. Search inside the process, not in a vector database service
**Why:** there are 27 sections of text. The index builds in under a second.
**Given up:** updates without a restart, and scale.
**Change it if:** there are more than about 50,000 sections, or several writers. Then use pgvector if PostgreSQL is already there, OpenSearch if not.

## 6. Small model to plan, larger model to write
**Why:** a plan is a short form to fill in. Prices differ by a factor of 20.
**Given up:** a second prompt to maintain.
**Change it if:** the evaluation shows that the small model writes answers equally well. That would cut the model bill by about 90%, so it is the first thing to test.

## 7. One workflow with fixed steps, not free agents
**Why:** every question follows the same path, so each step can be tested and explained to an auditor.
**Given up:** flexibility for tasks with an unknown number of steps.
**Change it if:** such a task appears. Add it as one new node with a step limit.

## 8. Build on a copy, publish only after the tests
**Why:** a test that runs after a table is replaced finds the error too late.
**Given up:** disk space for a second copy, and a few seconds.
**Change it if:** the data outgrows a copy. On AWS the same idea is an Iceberg branch that is merged after the tests.

## 9. Show the model finished examples
**Question:** the small model planned badly. Take a larger model, or change the prompt?
**What we tried:** more explanation for each metric made it worse (24, then 17 of 40). The raw plans showed the reason: the right metric, but the wrong kind of question. Seven short examples brought it to 38.
**Chosen:** examples in the prompt, and a fixed list of metric names in the output schema.
**Given up:** about 250 more input tokens for each question.
**Change it if:** a hosted model passes the same test without examples.
