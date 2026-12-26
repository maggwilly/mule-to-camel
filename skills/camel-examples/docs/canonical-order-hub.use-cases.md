# Enterprise use cases of E-Commerce Orders to a Canonical Model

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template gives the company one order model, whatever shop the order comes
from.

## Several shops, one order management (retail, direct-to-consumer brands)

A brand runs a Shopify store for consumers, a WooCommerce site for a second
brand, and a Magento 2 portal for its retailers. The OMS, the warehouse and
finance used to need three connectors each.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Sources | Shopify, WooCommerce, Magento 2 | SaaS, hosted WordPress, managed hosting | HTTPS webhooks, JSON |
| Target | Kafka `orders.canonical`, read by the OMS, the WMS and finance | Cloud | Kafka |

- **Adapt** — the canonical schema to the company's order model; the HMAC
  checks at the gateway.
- **Why this template** — adding a fourth shop is one mapping file.

## Marketplaces next to the own shop (retail)

Orders also come from marketplaces through a connector that relays them as
webhooks.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Sources | Own shop, marketplace connector (Amazon, Zalando, Cdiscount…) | SaaS | HTTPS, JSON |
| Target | Kafka, read by the OMS | Cloud | Kafka |

- **Adapt** — one mapping per marketplace as the connector delivers it; the
  marketplace's order id kept for the after-sales service.

## Acquired brands on other platforms (groups after an acquisition)

A group buys brands that keep their platform for a few years.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Sources | The acquired brands' shops | SaaS or self-hosted | HTTPS, JSON |
| Target | The group's order platform | Cloud | Kafka |

- **Adapt** — a mapping per brand; the source name in the order id, so that
  numbers that collide across brands stay distinct.

## When it does not fit

- When the orders arrive as XML (EDI, UBL), see `xml-content-router`.
- For an order that must be stored and answered once per request key, see `order-intake-api`.
