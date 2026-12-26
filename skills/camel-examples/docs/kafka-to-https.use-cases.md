# Enterprise use cases of Kafka Records to an HTTPS Service

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template delivers events to a system that only takes HTTP calls, retrying it while it is down and setting aside what it refuses.

## Orders to a warehouse management system (retail, logistics)

The order service publishes each paid order on Kafka. The warehouse management system is a SaaS that receives orders through a REST API and has maintenance windows on Sunday nights.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Kafka topic `orders.paid` | Company cluster | Kafka |
| Target | WMS order API | SaaS | HTTPS, JSON, OAuth 2 client credentials |

- **Adapt** — `target.api.url`, the mapping to the WMS order format, the token.
- **Why this template** — during maintenance the orders wait in Kafka and are retried; an order the WMS refuses (unknown article) goes to the dead letter topic for the support team.

## Customer notifications through a messaging provider (telecom, services)

Business events — invoice available, appointment confirmed — must become SMS or e-mails sent by a messaging provider's API.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Kafka topic `notifications.requested` | Cloud | Kafka |
| Target | SMS and e-mail API (Twilio, Brevo…) | SaaS | HTTPS, JSON, API key |

- **Adapt** — the mapping to the provider's message format, `delivery.max-redeliveries` within the provider's rate limit.

## Claims to a legacy policy system's REST adapter (insurance)

New claims are captured by a modern front and published on Kafka. The policy administration system is a legacy application with a REST adapter that only one team maintains and that is often slow.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Kafka topic `claims.submitted` | On-premise cluster | Kafka |
| Target | REST adapter of the policy system | On-premise, legacy | HTTPS inside the network |

- **Adapt** — longer `delivery.max-redelivery-delay`; the consumer group kept across deployments.

## When it does not fit

- When several calls must be made in order for one event, see `deal-won-to-erp`.
- If the target speaks SOAP, add the envelope of `soap-to-rest-facade` before the call.
