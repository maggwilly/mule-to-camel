# Enterprise use cases of Won CRM Deal to ERP Invoice

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template runs a business process across several systems — here from the sale to the invoice — so that each step can be retried without doing it twice.

## Quote to cash for a B2B software company (software, services)

A deal won in the CRM must become a customer and an invoice in the ERP, and the account manager must see the invoice number on the deal. It used to be done by hand by finance.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Deal events from the CRM, through `crm-webhook-to-kafka` | Kafka | Kafka |
| ERP | Odoo, NetSuite, Sage or Business Central | SaaS | HTTPS, REST, token |
| CRM | CRM, to write the invoice number back | SaaS | HTTPS, REST |

- **Adapt** — the ERP's customer and invoice endpoints, the invoice mapping (lines, taxes, payment terms).
- **Why this template** — an ERP outage delays the invoice instead of losing it; a retried deal never creates a second invoice, thanks to the `Idempotency-Key`.

## Signed contracts to an on-premise ERP (industrial equipment)

Contracts signed electronically must open a sales order in an on-premise ERP, which exposes a REST layer in front of an older application.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | E-signature events | SaaS, through Kafka | Kafka |
| ERP | REST layer of an on-premise ERP (SAP through a gateway, Infor, a home-grown ERP) | On-premise, legacy behind REST | HTTPS through a private link |

- **Adapt** — the ERP has no idempotency key, so look the order up by contract number before creating it, as the customer step does.

## Subscriptions to the billing platform (telecom, media)

A subscription sold in the CRM must be created in the subscription billing platform, then its id written on the CRM account.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | CRM events | Kafka | Kafka |
| Billing | Subscription billing (Zuora, Chargebee…) | SaaS | HTTPS, REST |
| CRM | CRM | SaaS | HTTPS, REST |

- **Adapt** — the steps, which are account, subscription and write-back; the parked topic watched by billing operations.

## When it does not fit

- When one call is enough, see `kafka-to-https`.
- The process waits for people, days long. A workflow engine fits better than a route.
