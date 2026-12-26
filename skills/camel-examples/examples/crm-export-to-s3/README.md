# crm-export-to-s3

Every night, reads every contact of the CRM page by page and writes them as one
JSON Lines file in S3, partitioned by date. A page that fails is retried; when
it still fails, nothing is written rather than a partial export.

```
quartz cron {{export.cron}} ──▶ loop while hasMore
   GET {{crm.url}}/contacts?page=N&size={{export.page-size}} (retried) ──▶ lines
──▶ s3://{{s3.bucket}}/exports/contacts/date=YYYY-MM-DD/contacts-HHmmss.jsonl
```

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-export-failures.camel.yaml` | error handling `export-failures`: A page the CRM cannot give now is asked again with an exponential back-off; when it still cannot, the export is abandoned and nothing is written, r... |
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: Reading a page handles none of its errors, so that the export retries that page. |
| `routes/route-export-contacts.camel.yaml` | route `export-contacts`: Every night, reads every contact of the CRM page by page and writes them as one JSON Lines file in S3, partitioned by date. |
| `routes/route-fetch-page.camel.yaml` | route `fetch-page`: Reads one page of contacts. |
| `mapping/page-to-lines.jsonata` | JSONata mapping |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `export.cron` | `0 0 2 * * ?` | when the export runs (Quartz cron) |
| `crm.url` / `CRM_TOKEN` | `https://api.crm.example/crm/v1` | CRM API |
| `s3.bucket` / `S3_ACCESS_KEY` / `S3_SECRET_KEY` | `crm-exports` | where the file goes |

The full documentation is in the wiki of this repository.
