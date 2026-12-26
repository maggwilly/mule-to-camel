# Kafka to Snowflake by micro-batches with staging, a MERGE on the last version and offsets committed after the load

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

Analysts want the orders in Snowflake within minutes, one row per order, as it is
now. Inserting record by record is slow and costly in Snowflake; loading a batch
and committing Kafka before it is in Snowflake can lose it. The integration reads
Kafka by batches, stages each batch in one statement, merges it into the target
table, removes it from the staging table, and commits the offsets last.

`kafka` in batching mode (manual commit) → records checked as JSON → `sql` batch
insert into `ORDERS_STAGING` → `MERGE` into `ORDERS`, last offset per order →
staging rows deleted → offsets committed.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-load-failures.camel.yaml` | error handling `load-failures`: Snowflake unreachable or a statement refused is retried, then left unhandled, so that the consumer does not commit and reads the batch again from t... |
| `routes/route-load-batch.camel.yaml` | route `load-batch`: Takes the records of Kafka by batches, stages the valid ones in Snowflake in one batch insert, merges them into the target table, then commits the ... |
| `routes/route-reject-record.camel.yaml` | route `reject-record`: Puts a record whose value is not a JSON object on the rejected topic, as it came, with its position and the reason, so that it does not stop the lo... |
| `db/snowflake/create-tables.sql` | SQL that creates the Snowflake tables, run once before the first deployment |
| `application.properties` | configuration, every value overridable per environment |

## Error handling

| what happens | what the integration does |
|---|---|
| a record that is not a JSON object | sent to `kafka.topic.rejected` with its position and the reason; the batch goes on without it |
| Snowflake unreachable, or a statement refused | retried `snowflake.max-redeliveries` times, then left unhandled, so nothing is committed and the consumer reads the batch again from the same offsets, for as long as it fails |
| the integration restarts | it goes on from the committed offsets, and a batch loaded is not loaded again |
| a batch loaded twice (a failure after the MERGE, before the commit) | the MERGE gives the same table, because the last version of each order wins again |

The tests ran against fakesnow, a Snowflake emulator, with the Snowflake JDBC driver.
They covered three orders and a later version of one of them in one batch — four rows staged,
three orders, the later version kept — a record that was not JSON set aside, a
restart that reloaded nothing, and fakesnow stopped, when the batch was retried
without commit until it came back, then loaded.

## The SQL

`db/snowflake/create-tables.sql` creates the two tables. The MERGE parses the
staged JSON with `PARSE_JSON`, keeps the last version of each order with
`QUALIFY ROW_NUMBER() OVER (PARTITION BY … ORDER BY KAFKA_OFFSET DESC) = 1`, and
writes typed columns (`DOC:totals.grandTotal::number(14, 2)`) next to the whole
document in a `VARIANT` column, for the fields nobody asked for yet.

## Things worth knowing

- The Snowflake JDBC driver needs `--add-opens=java.base/java.nio=ALL-UNNAMED`
  on Java 17 and later, for Arrow; without it the first query fails with
  `ExceptionInInitializerError` in `UnsafeAllocationManager`. Set it in the JVM
  setting of the integration.
- `JDBC_QUERY_RESULT_FORMAT=JSON` in the JDBC address keeps results out of Arrow
  for the small results the integration reads.
- Key-pair authentication takes `authenticator=SNOWFLAKE_JWT` and `private_key_file`
  in the JDBC address; the private key file is mounted from a stored
  configuration, never put in the repository.
- The driver probes the cloud metadata address `169.254.169.254` at start-up and
  logs failed attempts outside a cloud; it goes on without it.
- Loading costs warehouse time. Larger batches (`batch.max-records`) cost fewer
  statements per order; a warehouse with `AUTO_SUSPEND` stops when traffic does.

## Deploying on RMIA Platform

See [How to use](How-to-use).
