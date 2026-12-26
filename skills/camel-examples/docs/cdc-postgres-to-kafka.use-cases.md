# Enterprise use cases of PostgreSQL Change Data Capture to Kafka

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template makes a database announce its changes, without touching the application that writes to it — often an application that cannot be changed.

## Orders of a home-grown ERP (distribution)

A distributor runs an ERP built in-house fifteen years ago on PostgreSQL. Nobody wants to change its code, but the new e-commerce and analytics systems need its orders as they happen.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | ERP database | On-premise, legacy application | PostgreSQL logical replication |
| Target | Kafka `erp.public.orders`, `erp.public.order_lines` | Company cluster | Kafka |

- **Adapt** — `cdc.tables`, the topic prefix, the replication role created by the DBA; the database reached through a private link.
- **Why this template** — no polling query on the ERP's tables, no trigger to add, no change lost when Kafka is down.

## Search index kept up to date (e-commerce)

The product catalogue lives in PostgreSQL. The search engine must reflect a price or stock change within seconds.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Catalogue database | Managed PostgreSQL (with logical replication enabled) | logical replication |
| Target | Kafka, read by the indexer | Cloud | Kafka |

- **Adapt** — the tables `products`, `prices`, `stock`; `replica identity full` so that deletes carry the product.

## Audit trail of customer data (insurance, banking)

Compliance requires a record of every change to customer data, with its before and after state, kept outside the application.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Customer database | On-premise | logical replication |
| Target | Kafka topic with long retention, archived to object storage | On-premise cluster | Kafka |

- **Adapt** — the event keeps the row before and after; retention of the topics set by compliance.

## When it does not fit

- The database is not PostgreSQL. Debezium has connectors for MySQL, SQL Server, Oracle and others, used the same way with another component.
- When logical replication cannot be enabled (some managed offers, no DBA agreement), poll with an incremental query as `contacts-db-to-crm` does.
