# erp-to-salesforce-bulk-upsert

On a schedule, reads the ERP accounts changed since the last run and upserts
them in Salesforce in one Bulk API 2.0 job, by external id; the rows Salesforce
refuses are kept in `sync_errors` with its reason, and the position only moves
once the job has completed.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: The job steps handle none of their errors, so that the scheduled run sees a failure and keeps its position. |
| `routes/configuration-sync-failures.camel.yaml` | error handling `sync-failures`: A run that cannot complete its job leaves the position where it was, so that the next run sends the same accounts again; an upsert by external id m... |
| `routes/route-bulk-upsert.camel.yaml` | route `bulk-upsert`: Runs one Bulk API 2.0 ingest job, upsert by external id, from creation to completion, and records the rows Salesforce refused. |
| `routes/route-record-refused-rows.camel.yaml` | route `record-refused-rows`: Reads the rows Salesforce refused in the job, with its reason for each, and keeps them in sync_errors for someone to fix in the ERP; a fixed accoun... |
| `routes/route-sync-accounts.camel.yaml` | route `sync-accounts`: On each run, reads the ERP accounts changed since the last position, upserts them in Salesforce in one Bulk API 2.0 job, records the rows Salesforc... |
| `db/migration/V1__sync_state.sql` | Flyway migration, run at start-up |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `camel.component.salesforce.login-url` / `SF_CLIENT_ID` / `SF_CLIENT_SECRET` | My Domain URL | connected app, OAuth client credentials |
| `sync.cron` | `0 0/15 * * * ?` | when a run starts |
| `salesforce.object` / `salesforce.external-id-field` | `Account` / `ERP_Id__c` | object and external id field |

The full documentation is in the wiki of this repository, on the pages Home,
How to use and Enterprise use cases.
