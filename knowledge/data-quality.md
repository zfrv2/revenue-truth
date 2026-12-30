# Data quality rules
Owner: Data platform team

## What happens to a bad row
A row that breaks its data contract goes to quarantine with the reason. It never reaches a report. The other rows in the file continue.

## Who fixes quarantined rows
The team that owns the source system fixes the row and sends the file again. The data platform team does not edit source data by hand.

## New columns
A source team must announce a new column five working days before it appears. An unannounced column breaks the contract and the rows are quarantined.

## Files that arrive twice
A file is recognised by its content, not its name. Sending the same file twice changes nothing.

## Late data
Events can arrive up to three days late. Web figures for the last three days are provisional.

## Freshness target
Yesterday's figures are ready by 07:00. If they are not, the dashboard shows the time of the last good load.
