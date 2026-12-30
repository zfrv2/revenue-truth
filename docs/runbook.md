# Runbook

## The daily load failed
1. Read the alert. It names the step: ingest or build.
2. **Ingest:** in the failed copy, look at `ops.loaded_files` for the last good file and at `ops.quarantine` for reasons.
   `select kind, reason, count(*) from ops.quarantine group by all order by 3 desc`
3. **Build:** the failed dbt test is named in the error. The failed copy is kept as `warehouse.building.duckdb`. The load runs on a copy, and a copy with a failed test is never published, so reports still show the last good day.
4. Fix the cause and start the load again. It is safe to repeat: files already loaded are skipped.

## The bridge does not match the ledger
This is severity 1. Do not switch the test off. Run the bridge query for the one month that fails, then compare step 5 (untracked orders) and step 4 (tax and shipping) with the last good day. The usual cause is a new kind of order that no step covers.

## The assistant gives a wrong answer
1. Find the trace id in `usage.jsonl`. It shows which model answered and what it cost.
2. Add the question to `evals/assistant.yml` with the right answer. See it fail.
3. Fix the prompt, the document or the metric. Run all evaluations, not only the new one.

## Rebuild everything
`python -m revenue_truth demo` creates new demo data first, so do not use it for this. Delete the warehouse file, then run `python -m revenue_truth load`.
