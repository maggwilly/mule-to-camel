# Enterprise use cases of XML Document Router by Type and Version

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template sorts mixed XML traffic so that each consumer receives only its
documents, in one format.

## B2B documents from an EDI translator (retail, consumer goods)

The EDI translator turns the EDIFACT messages of partners into UBL XML and puts
them all on one queue, whether orders, despatch advices or invoices.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | EDI translator | On-premise, legacy | Kafka, or JMS bridged to Kafka |
| Targets | Order management, warehouse, accounts payable | Mixed | Kafka, one topic per type |

- **Adapt** — the document types the partners send; the sender key to the GLN
  of the parties.
- **Why this template** — a new document type does not reach a consumer that
  cannot read it; it waits in the unrouted topic.

## Migration from a legacy order format (manufacturing)

The former ERP sent orders in its own XML format; some suppliers' systems still
produce it. The new order management only takes UBL.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Partners still on the legacy format, and UBL partners | Partners | XML over SFTP or AS2, loaded into Kafka |
| Target | Order management | Cloud | Kafka, UBL Order 2.1 |

- **Adapt** — the stylesheet to the legacy format and its codes; the unit map.
- **Why this template** — the migration happens in one stylesheet; partners
  move to UBL at their own pace.

## Customs and trade documents (logistics, freight forwarding)

A forwarder receives declarations, manifests and status messages, each in its
schema and version.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Customs gateway, carriers | Public and partner systems | XML |
| Targets | Customs filing, track and trace | On-premise and cloud | Kafka |

- **Adapt** — the namespaces of the customs schemas, with the version read from
  the namespace or an element.

## When it does not fit

- If the documents are JSON, route on a JSONPath expression the same way.
- When the content must be checked and booked, see `ubl-invoice-to-erp`.
