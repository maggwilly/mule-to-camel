# Nightly paginated CRM export to S3 as JSON Lines with a cron schedule, a loop, page retries and all-or-nothing writes

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

Analytics, the data warehouse or a backup need the CRM's contacts every day. The
export reads them page by page on a schedule, retries a page the CRM cannot give
now, and writes one JSON Lines file per run in S3, in a date partition the data
platform can read. A run that cannot read every page writes nothing, so that a
partial file is never taken for a complete one.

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

## Error handling

| what happens | what the route does |
|---|---|
| a page answers 429 or 503 once | the HTTP client retries it once by itself |
| a page keeps failing, or the CRM is unreachable | that page is retried `crm.max-redeliveries` times with a doubling delay, the pages read are kept; then `export.failed` and nothing is written |
| the CRM refuses a page (other 4xx) | `export.failed` at once, nothing written |
| the CRM keeps saying there is more | the loop stops at `export.max-pages`, logged `export.page_limit` |
| no contact at all | `export.empty`, no file |

The next run starts from the first page again, because an export is a snapshot, not an
increment. In the tests, a page failing once was read on the second try and the three
contacts written; an unreachable CRM gave four attempts and no file.

## The file

```
exports/contacts/date=2026-11-26/contacts-021000.jsonl
{"id":"CRM-C-1","email":"a@firefly.example","name":"Ada"}
{"id":"CRM-C-2","email":"b@acme.example","name":"Bob"}
```

One contact per line, as the CRM gave it. `date=` partitions are read as a
column by Athena, Spark, Trino or BigQuery external tables.

### Held in memory until the end

The lines are kept in memory until the last page, which is what makes the export
all-or-nothing. For millions of contacts, write each page as a part of a
multipart upload, or to a file on a volume, and keep the final rename as the
moment the export becomes visible.

## Configuration

| property | default | what it is |
|---|---|---|
| `export.cron` | `0 0 2 * * ?` | Quartz cron (seconds, minutes, hours, day, month, weekday) |
| `export.page-size` | `100` | contacts per page |
| `export.max-pages` | `10000` | safety limit |
| `crm.url` / `crm.token` | `https://api.crm.example/crm/v1` / `${CRM_TOKEN}` | CRM API |
| `crm.max-redeliveries` / `crm.redelivery-delay` | `3` / `5000` | retries of a page |
| `s3.region`, `s3.access-key`, `s3.secret-key` | `eu-west-3`, `${S3_ACCESS_KEY}`, `${S3_SECRET_KEY}` | S3 access |
| `s3.override-endpoint` / `s3.endpoint` / `s3.force-path-style` | `false` / AWS / `false` | for an S3-compatible store |
| `s3.bucket` | `crm-exports` | destination bucket |

## Running it locally

```bash
docker run -d --name s3 -p 19090:9090 adobe/s3mock:4.2.0 && curl -X PUT http://localhost:19090/crm-exports
docker run -d --name crm -p 18089:8080 wiremock/wiremock:3.9.1
mvn package
CRM_TOKEN=c S3_ACCESS_KEY=test S3_SECRET_KEY=test java "-Dexport.cron=0/30 * * * * ?" \
  -Dcrm.url=http://localhost:18089/crm/v1 -Ds3.override-endpoint=true -Ds3.endpoint=http://localhost:19090 \
  -Ds3.force-path-style=true -jar target/quarkus-app/quarkus-run.jar
```

Stub `GET /crm/v1/contacts` with `page=0`, `page=1` (`hasMore: true`) and an
empty last page (`hasMore: false`).

## Things worth knowing

- The page number is `CamelLoopIndex`, which the `loop` sets on each turn. It
  does not exist before the first turn, so it cannot be part of the loop's own
  condition; the page limit is checked inside the loop.

## Deploying on RMIA Platform

Create the integration from this template, keep the CRM token and the S3 keys
in Secret Manager, and run a single replica. Quartz is not clustered here, and
two replicas would each run the export.
