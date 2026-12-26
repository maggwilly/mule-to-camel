# contacts-db-to-crm

Keeps the CRM's contacts in step with the customer database. On each run, the
customers changed since the last position are upserted in the CRM, at a pace its
API accepts. A contact the CRM refuses is recorded in `sync_errors` and the
others carry on.

```
timer ──▶ position (sync_state) ──▶ customers changed after (updated_at, id), batch
  ──▶ split ──▶ throttle ──▶ PUT {{crm.url}}/contacts/external/{external_id}
        429/5xx → retried · still failing or refused → sync_errors
  ──▶ position moved past the batch
```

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

| property | default | what it is |
|---|---|---|
| `sync.period` / `sync.batch-size` | `300000` / `200` | how often, how many per run |
| `crm.url` / `CRM_TOKEN` | `https://api.crm.example/crm/v1` | CRM API |
| `crm.max-calls-per-second` | `5` | rate the CRM is called at |
| `quarkus.datasource.*` / `DB_PASSWORD` | `localhost:5432/customers` | customer database |

The full documentation is in the wiki of this repository.
