# Contract-first order API with idempotency keys and a transactional outbox

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

An order API that a client can call again safely, whose events can neither be
lost nor sent for an order that was not stored. The contract is an OpenAPI file;
the order is validated against a JSON Schema; the order and its event are
written by one SQL statement; a relay publishes the events to Kafka.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/orders-api.camel.yaml` | REST contract, read from `api/orders-api.yaml` |
| `routes/route-create-order.camel.yaml` | route `create-order`: Validates the order against its schema and stores it with its event in one statement; a retry with the same Idempotency-Key gets the first answer a... |
| `routes/route-get-order.camel.yaml` | route `get-order`: Gives back one stored order. |
| `routes/route-outbox-relay.camel.yaml` | route `outbox-relay`: Publishes the events stored with the orders, oldest first. |
| `schema/order.schema.json` | JSON Schema the input is validated against |
| `api/orders-api.yaml` | OpenAPI contract |
| `db/migration/V1__orders_and_outbox.sql` | Flyway migration, run at start-up |
| `application.properties` | configuration, every value overridable per environment |

## Error handling

| what happens | what the caller gets / what the route does |
|---|---|
| no `Idempotency-Key` | 400 `order.invalid` |
| body does not follow the schema | 400, with each schema error in `detail` |
| same key, same body (a retry) | 200, the orderId of the first call; nothing stored twice |
| same key, another body | 422 `idempotency_key.reused` |
| unknown order, or an id that is not a UUID | 404 |
| Kafka down | the order is still taken (201); its event waits in the outbox and is published when Kafka answers |

### Why an outbox

Writing the order and then publishing to Kafka leaves two windows. Either the order is
stored and the event lost when Kafka fails, or the event is sent for an order whose
transaction then failed. Here the event is a row of the same statement as the
order, so both exist or neither does. The relay publishes it afterwards and marks it
published only once Kafka has taken it. Delivery is at least once. A crash
between the publication and the mark sends the event again, so consumers should
use the `orderId` key to recognise it.

## Configuration

| property | default | what it is |
|---|---|---|
| `quarkus.datasource.jdbc.url` | `jdbc:postgresql://localhost:5432/orders` | database; the tables are created by Flyway |
| `quarkus.datasource.username` / `password` | `orders` / `${DB_PASSWORD}` | credentials |
| `kafka.brokers` | `localhost:9092` | bootstrap servers |
| `kafka.topic` | `orders.created` | topic of the order events |
| `outbox.poll-delay` | `2000` | ms between two reads of the outbox |

## Running it locally

```bash
docker run -d --name orders-db -p 15432:5432 -e POSTGRES_DB=orders -e POSTGRES_USER=orders -e POSTGRES_PASSWORD=orders-local postgres:16-alpine
docker run -d --name nisshi -p 9092:9092 ghcr.io/nisshi-io/nisshi:latest broker --listener-url tcp://0.0.0.0:9092 --advertised-listener-url tcp://localhost:9092 --storage-engine memory://nisshi/
docker exec nisshi /nisshi topic create orders.created --partitions 1
mvn package
DB_PASSWORD=orders-local java -Dquarkus.datasource.jdbc.url=jdbc:postgresql://localhost:15432/orders -jar target/quarkus-app/quarkus-run.jar

curl -i -H 'Content-Type: application/json' -H 'Idempotency-Key: k-1' \
  -d '{"customerId":"C-100","currency":"EUR","lines":[{"sku":"SKU-1","quantity":2,"unitPrice":34.45}]}' \
  http://localhost:8080/api/orders
```

Send the same request again to get 200 and the same orderId.

## Things worth knowing

- The validation messages come from the JSON Schema library in the JVM's
  language; set `-Duser.language=en` for English messages.
- An in-memory broker that restarts loses its producer state, and a running
  producer then gets `UNKNOWN_PRODUCER_ID` until it is restarted; a persistent
  broker does not have that problem.

## Deploying on RMIA Platform

Create the integration from this template, give it a PostgreSQL database
(password in Secret Manager as `DB_PASSWORD`), set the brokers, and publish the
API on a gateway in API Manager with the contract in `api/orders-api.yaml`.
