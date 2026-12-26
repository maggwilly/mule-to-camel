# Enterprise use cases of Order Intake API with Transactional Outbox

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template takes in requests that must be recorded exactly once, even when the client sends them again, and announces each to the rest of the company without ever announcing one that was not stored.

## B2B order API for distributors (wholesale, industrial supplies)

Distributors' purchasing systems send orders directly, machine to machine. Their networks are unreliable, so they send again when they get no answer.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Distributor's ERP or e-procurement | Partner, SaaS or on-premise | HTTPS, JSON, OAuth 2 client credentials through the gateway |
| Store | Orders database | Managed PostgreSQL | JDBC |
| Events | Kafka `orders.created`, read by billing and logistics | Company cluster | Kafka |

- **Adapt** — the OpenAPI contract and the JSON Schema to the order format; the partner's purchase order number as the `Idempotency-Key`.
- **Why this template** — a retried call gets the first answer; billing never sees an order that was rolled back.

## Appointment booking for a healthcare network (healthcare)

Patients book through an app and a call centre tool. A booking must not be taken twice, and the scheduling, reminder and billing systems must all hear of it.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Patient app, call centre tool | Cloud | HTTPS, JSON |
| Store | Bookings database | PostgreSQL in a certified hosting | JDBC, TLS |
| Events | Kafka `appointments.booked` | Cloud | Kafka |

- **Adapt** — the schema to the booking; the database in a health-data certified hosting.

## Payment instructions from internal applications (banking)

Internal applications submit payment instructions to the payment hub. A duplicate payment is the worst outcome.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Internal applications | On-premise | HTTPS inside the network |
| Store | Payment hub database | On-premise PostgreSQL | JDBC |
| Events | Kafka `payments.instructed`, read by the payment engine | On-premise cluster | Kafka |

- **Adapt** — the instruction identifier as the key; one replica, so that events keep their order.

## When it does not fit

- If the request must be answered with data from other systems, see `rest-to-https`.
- When nothing needs to be stored by the integration, publish directly, as `crm-webhook-to-kafka` does.
