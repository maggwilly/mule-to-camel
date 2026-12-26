# Enterprise use cases of Scheduled HTTPS Poll to Kafka

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template turns a system that can only be asked — no webhook, no events — into a stream of events, each published once.

## Ticket status changes from an IT service desk (IT operations)

Operations wants an event each time an incident changes state, to page the on-call engineer and update dashboards. The service desk is a SaaS that offers a REST API but no outgoing webhooks on the plan the company has.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Service desk REST API (ServiceNow, Jira Service Management…) | SaaS | HTTPS, JSON, basic auth or token |
| Target | Kafka topics `incidents.open`, `incidents.resolved` | Company cluster | Kafka |

- **Adapt** — `source.api.url` with a filter on recently updated tickets, the mapping of the state field, the topic names.
- **Why this template** — the idempotent consumer keeps a ticket polled ten times from being published ten times.

## Shipment tracking from carriers (logistics)

A logistics company follows parcels at several carriers. Each carrier offers a tracking API to poll; customers must be told when a parcel is delivered.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Carrier tracking API | SaaS (carrier) | HTTPS, JSON, API key |
| Target | Kafka topic `shipments.delivered`, read by the notification service | Cloud | Kafka |

- **Adapt** — one integration per carrier, each with its URL and mapping; `poll.period` to the rate the carrier allows.

## Exchange rates for finance (finance)

Finance systems need the reference exchange rates of the day. The central bank publishes them on a public HTTPS endpoint, updated once a day.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Central bank reference rates | Public endpoint | HTTPS, JSON or XML |
| Target | Kafka topic `fx.rates`, read by ERP and pricing | On-premise cluster | Kafka |

- **Adapt** — `poll.period` to an hour, the mapping to one record per currency, the key to the currency pair.

## When it does not fit

- If the source can call you, receive its webhooks with `crm-webhook-to-kafka` instead of polling.
- When the source is a database, capture its changes with `cdc-postgres-to-kafka`.
