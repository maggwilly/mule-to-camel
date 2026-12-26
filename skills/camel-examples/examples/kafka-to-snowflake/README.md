# kafka-to-snowflake

Loads the canonical orders of a Kafka topic into Snowflake by micro-batches, where each
batch is staged in one JDBC batch insert, merged into the target table — the last
version of each order wins — and only then are its offsets committed.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-load-failures.camel.yaml` | error handling `load-failures`: Snowflake unreachable or a statement refused is retried, then left unhandled, so that the consumer does not commit and reads the batch again from t... |
| `routes/route-load-batch.camel.yaml` | route `load-batch`: Takes the records of Kafka by batches, stages the valid ones in Snowflake in one batch insert, merges them into the target table, then commits the ... |
| `routes/route-reject-record.camel.yaml` | route `reject-record`: Puts a record whose value is not a JSON object on the rejected topic, as it came, with its position and the reason, so that it does not stop the lo... |
| `db/snowflake/create-tables.sql` | SQL that creates the Snowflake tables, run once before the first deployment |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `quarkus.datasource.jdbc.url` / `SNOWFLAKE_ACCOUNT` | key-pair authentication | Snowflake account, database, warehouse, role |
| `snowflake.staging-table` / `snowflake.target-table` | `ORDERS_STAGING` / `ORDERS` | tables, created by `db/snowflake/create-tables.sql` |
| `batch.max-records` / `batch.interval-ms` | `500` / `5000` | size and pace of the batches |

The full documentation is in the wiki of this repository, on the pages Home,
How to use and Enterprise use cases.
