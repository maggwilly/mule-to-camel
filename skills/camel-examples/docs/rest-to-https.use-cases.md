# Enterprise use cases of REST API over an HTTPS Backend

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template puts a contract you own in front of a system you do not own, and keeps that system's failures from reaching your callers as they are.

## Customer profile API for a mobile banking app (banking)

The mobile app needs a customer's profile. The profile lives in the core banking system, behind a REST API that the bank's provider hosts and that slows down every evening during batch processing.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Mobile app, through the API gateway | SaaS edge | HTTPS, JSON, OAuth 2 |
| Backend | Core banking REST API | Provider's data centre | HTTPS, JSON, mutual TLS |

- **Adapt** — `customers.api.url`, the path in `route-get-customer`, the JSONata mapping to the app's model; the client certificate as a stored configuration.
- **Why this template** — during the batch window the circuit opens and the app gets a fast, explicit answer instead of a spinner; the bank's backend is not hammered while it recovers.

## Product availability for an e-commerce front (retail)

The storefront shows stock per store. Stock comes from a warehouse management system, a SaaS whose API has a strict rate limit and occasional 503s.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Storefront back end | Cloud | HTTPS, JSON |
| Backend | WMS SaaS API | SaaS | HTTPS, JSON, API key |

- **Adapt** — the URL and the API key header, the mapping to `{sku, store, available}`, a shorter `customers.api.timeout` so that the page never waits more than a second.
- **Watch out** — cache the answer at the gateway for a few seconds when the rate limit is tight.

## Supplier data for a procurement portal (manufacturing)

Buyers look up supplier details held in an on-premise MDM application, published by the IT team as a REST service inside the company network.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Procurement portal | Cloud | HTTPS, JSON |
| Backend | Master data management | On-premise | HTTPS inside the network, through a private link |

- **Adapt** — the URL of the internal service reached through a private link, the mapping that hides internal codes.

## When it does not fit

- When the answer needs several backends at once, see `price-aggregator-api`.
- For a backend that speaks SOAP, see `soap-to-rest-facade`.
- If the call writes and must not be lost when the backend is down, put the request on Kafka and deliver it with `kafka-to-https`.
