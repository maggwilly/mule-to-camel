# Enterprise use cases of Supplier Price Aggregator API

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template asks several systems the same question at once and answers in a fixed time with what came back, saying what did not.

## Spare parts pricing for after-sales (automotive, industrial equipment)

After-sales advisors quote a part to a customer on the phone. Four distributors sell it, each with its own API; the advisor cannot wait for the slowest.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | After-sales application | Cloud | HTTPS, JSON |
| Suppliers | Distributor price APIs | SaaS, partners | HTTPS, JSON or XML, API keys |

- **Adapt** — one pipeline and one mapping per distributor; `suppliers.timeout` to what the advisor accepts.
- **Why this template** — the answer always comes back on time, with the distributors that answered and those that did not.

## Freight quotes from carriers (logistics)

A shipper compares the price and delay of several carriers for each shipment.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Transport management system | On-premise | HTTPS inside the network |
| Suppliers | Carrier rating APIs | SaaS | HTTPS, JSON |

- **Adapt** — the request built from weight, dimensions and destination instead of a SKU; `best` chosen on price or on delay.

## Room availability across hotel channels (travel)

A travel agency platform shows a hotel's best available rate across several channel managers.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Booking site | Cloud | HTTPS, JSON |
| Suppliers | Channel manager APIs, one legacy XML API | SaaS, one on-premise | HTTPS, JSON and XML |

- **Adapt** — an XSLT or JSONata mapping per channel; a cache at the gateway for repeated searches.

## When it does not fit

- When one backend is enough, see `rest-to-https`.
- If the answers must all arrive, whatever the delay, use an aggregator over Kafka instead of a synchronous API.
