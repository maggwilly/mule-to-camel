# ERP accounts to Salesforce with Bulk API 2.0, upserted by external id, with job follow-up and refused rows kept

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

The ERP is the reference for customer accounts; Salesforce must follow, for
thousands of accounts, without spending the daily API calls one record at a time.
Bulk API 2.0 takes a CSV of up to 150 MB in one job and processes it on the
Salesforce side. The integration reads what changed in the ERP, sends it as one
job, follows the job to its end, keeps the rows Salesforce refused, and moves
its position only then.

`quartz` cron → position in `sync_state` → accounts changed after
`(updated_at, erp_id)` → CSV with the Salesforce field names → `bulk2CreateJob`
(upsert, `ERP_Id__c`) → `bulk2CreateBatch` → `bulk2CloseJob` → `bulk2GetJob`
until `JobComplete` → `bulk2GetFailedResults` into `sync_errors` → position
moved.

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

## Error handling

| what happens | what the integration does |
|---|---|
| Salesforce refuses some rows (a required field missing, a value too long…) | each refused row goes to `sync_errors` with `sf__Error`, the row and the job id; the others are in Salesforce; the position moves |
| Salesforce unavailable (503), the token refused, the API limit reached | the run stops, logged `accounts.sync_failed`; the position does not move; the next run sends the same accounts again |
| the job ends `Failed` or `Aborted` | same, with the job's `errorMessage` |
| the job is still running after `sync.max-polls` checks | same; the job goes on in Salesforce and the next run sends the accounts again |
| the ERP database unreachable | same |

Sending the same accounts again is harmless, because an upsert by external id updates
the account it finds. A refused account is fixed in the ERP; its new
`updated_at` makes the next run send it again.

Tested against PostgreSQL and a Bulk API 2.0 mock with three accounts sent, one
refused for a missing `Name` and kept in `sync_errors`, the position moved past
the batch; then the job creation answered 503, the run failed and the position
stayed; then the next run sent the new account.

## The CSV

```csv
ERP_Id__c,Name,VAT_Number__c,BillingStreet,BillingCity,BillingPostalCode,BillingCountry,Phone,Website
ACC-0001,Ateliers Durand SAS,FR32412345678,12 rue des Forges,Lyon,69007,France,+33 4 72 00 00 01,https://durand.example
```

The SQL column aliases are the API names of the Salesforce fields, and the CSV
header lists them in order. `ERP_Id__c` and `VAT_Number__c` are custom fields to
create in Salesforce; `ERP_Id__c` must be marked *External ID* and *Unique*. With
State and Country picklists enabled, send `BillingCountryCode` (`FR`) instead of
`BillingCountry`.

## Things worth knowing

- The job's `Job` object carries `java.time.Instant` dates, so it is serialised with
  the `JavaTimeModule` of Jackson.
- A job costs a handful of API calls whatever its size — create, upload, close,
  and one per status check, which `sync.poll-delay` sets — instead of one per
  record; Bulk API 2.0 has its own daily limit on records processed.
- The Quartz trigger is `stateful`, which means a run that lasts longer than the interval
  is not started twice.

## What was tested, and what was not

The Bulk API 2.0 calls were answered by WireMock, following the shapes of the
Salesforce documentation; a real org was not reached. Test against a Developer
Edition org before production, since field-level security and validation rules decide
which rows Salesforce refuses.

## Deploying on RMIA Platform

See [How to use](How-to-use). Run a single replica.
