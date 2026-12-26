# Enterprise use cases of CRM Webhooks to Kafka

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template turns the webhooks of a SaaS application into events the whole company can consume, each once, by family.

## CRM events for the rest of the company (B2B services)

Several systems need to know what happens in the CRM. Billing needs it when a deal is won, support when a contact changes, marketing when a lead is qualified. Each used to poll the CRM on its own.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | CRM outgoing webhooks (HubSpot, Pipedrive, Salesforce outbound messages through a relay) | SaaS | HTTPS, JSON, shared token |
| Target | Kafka `crm.contacts`, `crm.deals`, `crm.events.other` | Company cluster | Kafka |

- **Adapt** — the schema to the CRM's payload, the routing on its event type field.
- **Why this template** — the CRM's retries do not become duplicate events; an event the integration could not publish is sent again by the CRM.

## Payment provider notifications (e-commerce)

The payment service provider calls a webhook for each payment authorised, captured or refunded.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Payment provider webhooks (Stripe, Adyen…) | SaaS | HTTPS, JSON, signed |
| Target | Kafka `payments.*` | Cloud | Kafka |

- **Adapt** — the signature check, because these providers sign the body with an HMAC, which needs a small processor in place of the token comparison.

## Field service app events (utilities, maintenance)

Technicians close interventions in a field service SaaS; the ERP and the customer portal need to know.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Field service management webhooks | SaaS | HTTPS, JSON |
| Target | Kafka `interventions.*`, read by the on-premise ERP connector | On-premise cluster, through a private link | Kafka |

- **Adapt** — event families `intervention.*`, `appointment.*`; a durable idempotent repository if the SaaS resends after hours.

## When it does not fit

- A SaaS that has no webhooks is polled with `timer-http-to-kafka`.
- When one event must trigger calls to other systems, consume the topic with `deal-won-to-erp` or `kafka-to-https`.
