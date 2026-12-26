# Incremental customer database to CRM synchronisation with a watermark, throttling and an error table

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

The customer database is the reference; the CRM must follow. Each run reads the
customers changed since the last position, upserts them in the CRM by their id
in the database, at a pace the CRM API accepts, and moves the position. A
contact that cannot be sent is kept in a table for someone to look at, without
stopping the others.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-contact-failures.camel.yaml` | error handling `contact-failures`: A contact the CRM cannot take now is retried with an exponential back-off; one it still refuses, or refuses outright, is recorded in sync_errors an... |
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: The CRM call handles none of its errors, so that the synchronisation retries it as a whole. |
| `routes/route-record-sync-error.camel.yaml` | route `record-sync-error`: Keeps the contact that could not be sent, and why, for someone to look at and send again. |
| `routes/route-sync-contacts.camel.yaml` | route `sync-contacts`: On each run, reads the customers changed since the last position, sends them to the CRM at a pace it accepts, then moves the position past the batch. |
| `routes/route-upsert-contact.camel.yaml` | route `upsert-contact`: Creates or updates one contact in the CRM, by its id in the customer database, so that sending it twice changes nothing. |
| `mapping/crm-contact.jsonata` | JSONata mapping |
| `db/migration/V1__sync_state.sql` | Flyway migration, run at start-up |
| `application.properties` | configuration, every value overridable per environment |

## Error handling

| what happens | what the route does |
|---|---|
| the CRM answers 429 or 5xx | retried `crm.max-redeliveries` times with a doubling delay; the HTTP client already retries one 429/503 by itself |
| still failing | the contact goes to `sync_errors` with the reason and the row; the batch carries on |
| the CRM refuses the contact (422…) | to `sync_errors` at once, with the CRM's answer |
| the database is unreachable | the run fails and the position does not move; the next run starts from the same place |

The position moves past the whole batch, contacts in error included. They are
in `sync_errors` (`resolved_at` null), to be fixed and sent again by changing
their row, which gives them a new `updated_at`.

### Why a pair (updated_at, id)

A single timestamp skips rows. When two customers changed in the same millisecond
fall on both sides of a batch limit, the second is never read. Comparing the pair
`(updated_at, id)` and ordering by it reads every row once.

### Upsert by external id

The contact is written to `PUT /contacts/external/{external_id}`, which creates
or updates it. Sending a contact twice, after a retry or a replay, changes
nothing.

## Configuration

| property | default | what it is |
|---|---|---|
| `sync.period` / `sync.delay` | `300000` / `10000` | ms between runs, before the first |
| `sync.batch-size` | `200` | customers read per run |
| `crm.url` / `crm.token` | `https://api.crm.example/crm/v1` / `${CRM_TOKEN}` | CRM API |
| `crm.max-calls-per-second` | `5` | throttle |
| `crm.max-redeliveries` / `crm.redelivery-delay` | `3` / `2000` | retries |
| `quarkus.datasource.jdbc.url` / `username` / `password` | `…/customers` / `sync` / `${DB_PASSWORD}` | customer database |

Flyway creates `sync_state` and `sync_errors` next to the existing `customers`
table (`baseline-on-migrate`, baseline version 0, since the schema is not empty).
The template expects `customers(id, external_id, email, full_name, phone,
updated_at)`; change the query and the mapping to your columns.

## Running it locally

```bash
docker run -d --name customers-db -p 15432:5432 -e POSTGRES_DB=customers -e POSTGRES_USER=sync -e POSTGRES_PASSWORD=sync-local postgres:16-alpine
docker exec customers-db psql -U sync -d customers -c "create table customers (id bigserial primary key, external_id varchar(64), email text, full_name text, phone text, updated_at timestamptz default now()); insert into customers (external_id, email, full_name) values ('C-1','ada@firefly.example','Ada Lovelace');"
docker run -d --name crm -p 18089:8080 wiremock/wiremock:3.9.1 --global-response-templating
mvn package
DB_PASSWORD=sync-local CRM_TOKEN=test java -Dquarkus.datasource.jdbc.url=jdbc:postgresql://localhost:15432/customers \
  -Dcrm.url=http://localhost:18089/crm/v1 -Dsync.period=10000 -jar target/quarkus-app/quarkus-run.jar
```

## Deploying on RMIA Platform

Create the integration from this template, point it at the customer database
(password in Secret Manager as `DB_PASSWORD`), keep the CRM token as `CRM_TOKEN`,
and run a single replica, so that two runs never read the same batch.
