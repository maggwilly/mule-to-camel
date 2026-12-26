# snowflake-to-salesforce

A reverse ETL that, on a schedule, reads in Snowflake the customer scores computed since
the last run and upserts them on the Salesforce accounts in one Bulk API 2.0 job;
the position and the rows Salesforce refused are kept in Snowflake.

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

| property | default | what it is |
|---|---|---|
| `quarkus.datasource.jdbc.url` / `SNOWFLAKE_ACCOUNT` | key-pair authentication | Snowflake account, database, warehouse, role |
| `snowflake.scores-table` | `CUSTOMER_SCORES` | where the scores are read |
| `sync.cron` | `0 0 6 * * ?` | when a run starts |

The full documentation is in the wiki of this repository, on the pages Home,
How to use and Enterprise use cases.
