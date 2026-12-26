# cdc-postgres-to-kafka

Change data capture for chosen PostgreSQL tables. Every insert, update and delete is
read from the write-ahead log by Debezium and published to one Kafka topic per
table, keyed by the primary key. Capture waits for Kafka rather than lose a
change.

```
debezium-postgres (pgoutput, slot, publication) ──▶ change-event
  c / u / d / r  → {"operation","table","key","row","committedAt"}
  → kafka <prefix>.<schema>.<table>, key = primary key
Kafka unreachable → retried in place, without end; capture waits
other failure     → retried, then the error topic
```

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-change-failures.camel.yaml` | error handling `change-failures`: Kafka being unreachable holds capture back until it answers again, so that no change is lost; a change that cannot be turned into an event is retri... |
| `routes/route-capture-changes.camel.yaml` | route `capture-changes`: Reads every insert, update and delete of the chosen tables from the PostgreSQL write-ahead log, and publishes each as an event on the topic of its ... |
| `routes/route-change-event.camel.yaml` | route `change-event`: Turns one captured change into an event keyed by the row's primary key, and publishes it. |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `cdc.database.*` / `CDC_DB_PASSWORD` | `localhost:5432/shop`, user `cdc` | source database |
| `cdc.tables` | `public.customers,public.orders` | tables captured |
| `cdc.topic-prefix` | `shop` | first part of the topic names |
| `cdc.offset-file` | `/deployments/data/cdc-offsets.dat` | where the position in the log is kept |

The full documentation is in the wiki of this repository.
