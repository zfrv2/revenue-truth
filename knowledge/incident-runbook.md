# Data incident runbook
Owner: Data platform team

## When to open an incident
Open an incident when a daily load fails twice, when more than 1 percent of rows in a file are quarantined, or when tracking coverage drops by more than 5 points in a day.

## Severity
Severity 1: finance figures are wrong or missing. Severity 2: web figures are wrong. Severity 3: a cosmetic or documentation problem.

## Response times
Severity 1 needs a reply within 30 minutes. Severity 2 needs a reply within 4 hours. Severity 3 is handled in the next sprint.

## How to run a day again
Load the corrected file and start the pipeline. Loads are safe to repeat. A full rebuild from raw files is the last option.

## Who to call
The data platform engineer on call decides the severity. Finance is told about every severity 1 incident.
