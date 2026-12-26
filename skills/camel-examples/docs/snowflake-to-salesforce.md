# Reverse ETL from Snowflake to Salesforce with scores read incrementally, a Bulk API 2.0 upsert and the position kept in Snowflake

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

The data team computes churn risk, lifetime value and segments in Snowflake; sales
works in Salesforce. The integration brings the scores to the accounts every
morning. It reads what was scored since its last run, sends it in one Bulk API 2.0
job, records the rows Salesforce refused next to the data, and moves its position
only once the job has completed.

`quartz` cron → position in `SYNC_STATE` → scores after `(SCORED_AT, ERP_ID)` →
CSV with the Salesforce field names → `bulk2CreateJob` (upsert, `ERP_Id__c`) →
`bulk2CreateBatch` → `bulk2CloseJob` → `bulk2GetJob` until `JobComplete` → refused
rows into `SYNC_ERRORS` → position moved.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: The job steps handle none of their errors, so that the scheduled run sees a failure and keeps its position. |
| `routes/configuration-sync-failures.camel.yaml` | error handling `sync-failures`: A run that cannot read Snowflake or complete its Salesforce job leaves the position where it was, so that the next run sends the same scores again;... |
| `routes/route-bulk-upsert.camel.yaml` | route `bulk-upsert`: Runs one Bulk API 2.0 ingest job, upsert by external id, from creation to completion, and records the rows Salesforce refused. |
| `routes/route-record-refused-rows.camel.yaml` | route `record-refused-rows`: Reads the rows Salesforce refused in the job, with its reason for each, and keeps them in SYNC_ERRORS in Snowflake, next to the data, for the data ... |
| `routes/route-sync-scores.camel.yaml` | route `sync-scores`: On each run, reads in Snowflake the customer scores computed since the last position, upserts them on the Salesforce accounts in one Bulk API 2.0 j... |
| `db/snowflake/create-tables.sql` | SQL that creates the Snowflake tables, run once before the first deployment |
| `application.properties` | configuration, every value overridable per environment |

## Error handling

| what happens | what the integration does |
|---|---|
| Salesforce refuses rows (an account without a required field…) | each refused row goes to `SYNC_ERRORS` with `sf__Error` and the job id; the position moves |
| Snowflake unreachable | the run stops before Salesforce is called, logged `scores.sync_failed`; the position does not move |
| Salesforce unavailable, the job `Failed` or `Aborted`, still running after `sync.max-polls` checks | the run stops; the position does not move; the next run sends the same scores again, which the upsert makes harmless |

In the tests against fakesnow, a Snowflake emulator, and a Bulk API 2.0 mock, three
scores were sent in one job, one was refused and kept in `SYNC_ERRORS`, and the position
moved to the last score; the next run sent nothing; with fakesnow stopped, the run failed
before any Salesforce job was created.

## The SQL

`db/snowflake/create-tables.sql` creates `SYNC_STATE` and `SYNC_ERRORS`.
Snowflake has no row comparison, so the position is written out as
`SCORED_AT > :w or (SCORED_AT = :w and ERP_ID > :id)`, ordered on the same pair.
Aliases in double quotes keep the case of the Salesforce field names
(`ERP_ID as "ERP_Id__c"`); without quotes Snowflake returns them in upper case.

## Things worth knowing

- The same JVM option and JDBC address as `kafka-to-snowflake`:
  `--add-opens=java.base/java.nio=ALL-UNNAMED`, key-pair authentication,
  `JDBC_QUERY_RESULT_FORMAT=JSON`.
- Snowflake returns column names in upper case, so the JSONPath expressions read
  `$.WATERMARK`, `$[-1].SCORED_AT`.
- The scores table can be a view over the data team's model; the integration
  only needs the four columns and `SCORED_AT`.
- The Bulk API part is the one of `erp-to-salesforce-bulk-upsert`, tested the
  same way.

## Deploying on RMIA Platform

See [How to use](How-to-use). Run a single replica.
