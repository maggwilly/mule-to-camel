# Enterprise use cases of AS2 Inbound EDI Messages to Kafka

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template is the AS2 front door of the company. What partners send over AS2
arrives on Kafka, for every system that needs it.

## Purchase orders from retailers (consumer goods, food industry)

Large retailers send their orders as EDIFACT ORDERS over AS2, and expect a signed
MDN within seconds; their GS1 EDI guidelines fix the message versions.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Sender | Retailer EDI platform | Partner, often legacy | AS2 over HTTPS, EDIFACT D96A EANCOM |
| Target | Kafka `edi.orders`, read by order management | Company cluster | Kafka |

- **Adapt** — one keystore entry per retailer certificate, one integration per
  retailer or per AS2 URL; `edi.message-types` to the messages agreed.
- **Why this template** — the MDN is positive only once the order is on Kafka;
  an order sent twice is not booked twice.

## Advance shipping notices from carriers and 3PLs (logistics)

Carriers and logistics providers announce shipments with DESADV, before the
trucks arrive at the warehouse.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Sender | Carrier or 3PL EDI | Partner | AS2, EDIFACT DESADV |
| Target | Kafka `edi.desadv`, read by the warehouse management | Cloud | Kafka |

- **Adapt** — the topic prefix per business; the unrouted topic watched for
  types the partner starts sending without notice.

## Replacing a VAN or an ageing EDI gateway (any company trading over EDI)

The company pays a value-added network or runs an old EDI gateway; it wants to
receive AS2 directly and feed modern systems.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Sender | Existing partners, moved one by one | Partners | AS2 |
| Target | Kafka, read by the EDI translator and the new applications | Company cluster | Kafka |

- **Adapt** — partners migrated one at a time, so that each gets the new URL and
  certificate while the others stay on the old channel.

## When it does not fit

- For a partner that sends over SFTP, see `sftp-to-sftp`. For one that sends over a web API, see `canonical-order-hub`.
- When the content must be translated into business documents, consume the topic
  with an EDI translator, because the template keeps the interchange as received.
