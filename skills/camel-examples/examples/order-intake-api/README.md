# order-intake-api

Takes orders in through an API described by an OpenAPI contract, once per
`Idempotency-Key`, and announces each on Kafka through a transactional outbox.

```
POST /api/orders ──▶ json-validator ──▶ one SQL statement: order + outbox event ──▶ 201
  same key, same order   → 200, the first answer again
  same key, other order  → 422
  invalid                → 400 with the schema errors
outbox-relay (every 2 s) ──▶ kafka {{kafka.topic}}, marked published once Kafka has it
```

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

| property | default | what it is |
|---|---|---|
| `quarkus.datasource.jdbc.url` / `DB_PASSWORD` | `jdbc:postgresql://localhost:5432/orders` / — | database |
| `kafka.brokers` / `kafka.topic` | `localhost:9092` / `orders.created` | where events go |
| `outbox.poll-delay` | `2000` | ms between two reads of the outbox |

The full documentation is in the wiki of this repository.
