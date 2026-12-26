# PostgreSQL change data capture to Kafka with Debezium, without losing a change

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

The changes of a database, as they are committed, become events other systems
can consume, without touching the application that writes to the database.
Debezium reads the PostgreSQL write-ahead log through a logical replication slot;
each change is published to the topic of its table, keyed by its primary key, so
that the changes of one row stay in order.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-change-failures.camel.yaml` | error handling `change-failures`: Kafka being unreachable holds capture back until it answers again, so that no change is lost; a change that cannot be turned into an event is retri... |
| `routes/route-capture-changes.camel.yaml` | route `capture-changes`: Reads every insert, update and delete of the chosen tables from the PostgreSQL write-ahead log, and publishes each as an event on the topic of its ... |
| `routes/route-change-event.camel.yaml` | route `change-event`: Turns one captured change into an event keyed by the row's primary key, and publishes it. |
| `application.properties` | configuration, every value overridable per environment |

## Error handling

| what happens | what the route does |
|---|---|
| Kafka unreachable | the publication is retried in place, for as long as it takes (delay doubling up to `cdc.max-redelivery-delay`); capture waits; nothing is lost |
| a change cannot be turned into an event | retried `cdc.max-redeliveries` times, then sent as it is to `kafka.error-topic` |
| the application stops | Debezium resumes from the offset file at the next start, without a new snapshot |

Kafka failures are never dead-lettered because Debezium moves its position once the
route returns, whatever happened. A change sent to an error topic on the same
unreachable broker, or given up after a few retries, would be skipped for good.
This was tested by stopping Kafka for 90 s while a row was inserted. The change
was retried 13 times and published once Kafka was back.

## Preparing the database

```sql
alter system set wal_level = logical;     -- restart PostgreSQL afterwards
create role cdc with login replication password '...';
grant select on public.customers, public.orders to cdc;
alter table public.customers replica identity full;   -- deletes then carry the whole row
```

Without `replica identity full`, a delete carries only the primary key. The
publication is created by Debezium for the listed tables
(`publicationAutocreateMode: filtered`); the role needs the right to create it,
or a DBA creates it beforehand.

## Configuration

| property | default | what it is |
|---|---|---|
| `cdc.name` | `shop` | name of the Debezium engine |
| `cdc.database.host` / `port` / `name` / `user` | `localhost` / `5432` / `shop` / `cdc` | source database |
| `cdc.database.password` | `${CDC_DB_PASSWORD}` | from the environment |
| `cdc.tables` | `public.customers,public.orders` | tables captured |
| `cdc.topic-prefix` | `shop` | topics are `<prefix>.<schema>.<table>` |
| `cdc.slot` / `cdc.publication` | `camel_cdc` | replication slot and publication |
| `cdc.snapshot-mode` | `initial` | read the existing rows first |
| `cdc.offset-file` | `/deployments/data/cdc-offsets.dat` | must be on a persistent volume |
| `kafka.error-topic` | `shop.changes.errors` | changes that could not be converted |
| `kafka.max-block-ms`, `request-timeout-ms`, `delivery-timeout-ms` | `60000`, `30000`, `120000` | how long one publication waits before it is retried |

## Running it locally

```bash
docker run -d --name shop-db -p 15432:5432 -e POSTGRES_DB=shop -e POSTGRES_USER=cdc -e POSTGRES_PASSWORD=cdc-local postgres:16-alpine -c wal_level=logical
docker exec shop-db psql -U cdc -d shop -c "create table customers (id serial primary key, name text, email text); alter table customers replica identity full; create table orders (id serial primary key, total numeric);"
docker run -d --name nisshi -p 9092:9092 ghcr.io/nisshi-io/nisshi:latest broker --listener-url tcp://0.0.0.0:9092 --advertised-listener-url tcp://localhost:9092 --storage-engine memory://nisshi/
for t in shop.public.customers shop.public.orders shop.changes.errors; do docker exec nisshi /nisshi topic create $t --partitions 1; done
mvn package
CDC_DB_PASSWORD=cdc-local java -Dcdc.database.port=15432 -Dcdc.offset-file=/tmp/cdc-offsets.dat -jar target/quarkus-app/quarkus-run.jar
docker exec shop-db psql -U cdc -d shop -c "insert into customers (name) values ('Acme'); update customers set email='it@acme.example'; delete from customers;"
```

## Things worth knowing

- A replication slot keeps the log until it is read, so an integration stopped for
  days makes the database keep its WAL. Monitor `pg_replication_slots`.
- Delete the slot (`pg_drop_replication_slot`) when the integration is removed.
- The offset file must survive a restart, or the next start takes a new snapshot.

## Deploying on RMIA Platform

Create the integration from this template, mount a persistent volume at the
directory of `cdc.offset-file` (Storages in Runtime Manager), keep the database
password in Secret Manager as `CDC_DB_PASSWORD`, and run a single replica, because two
engines on the same slot would compete for it.
