# Enterprise use cases of Kafka Events to Snowflake, Micro-Batches

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template lands business events in the data warehouse, as tables analysts can
query, without a separate ingestion product.

## Orders from every shop in the warehouse (retail, e-commerce)

The canonical orders of `canonical-order-hub` feed sales reporting, margin
analysis and demand forecasting.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Kafka `orders.canonical` | Company cluster | Kafka |
| Target | Snowflake `ORDERS` | SaaS (AWS, Azure or GCP region) | JDBC over HTTPS, key-pair authentication |

- **Adapt** — the typed columns of the MERGE to what reporting needs; the
  `VARIANT` column keeps the rest.
- **Why this template** — an order that changes status is one row with its last
  state, not one row per event; nothing is lost when Snowflake is unavailable.

## Payments and refunds for finance (fintech, marketplaces)

Finance reconciles payments with the bank statements in Snowflake every morning.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Kafka `payments.*` | Cloud | Kafka |
| Target | Snowflake `PAYMENTS` | SaaS | JDBC |

- **Adapt** — the key to the payment id; `batch.interval-ms` to the freshness
  finance needs.

## IoT measurements for operations analytics (manufacturing, utilities)

Machine and meter readings arrive on Kafka at high rates.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Kafka `telemetry.*` | On-premise cluster | Kafka |
| Target | Snowflake | SaaS | JDBC |

- **Adapt** — an append instead of a MERGE (every reading is kept), larger
  batches; above a few thousand records per second, Snowpipe Streaming fits
  better than JDBC.

## When it does not fit

- When the data comes from a database, use change data capture, as `cdc-postgres-to-kafka`
  does, then this template.
- Files that land in a bucket are read by Snowflake itself with `COPY INTO` or Snowpipe.
