# XML content-based router with XPath on the root namespace, XSLT conversion of a legacy format and nothing routed by guess

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

An EDI translator, a supplier portal or a mail gateway puts every XML document it
receives on one topic. Consumers want only their own kind. The integration reads
the root element and its namespace, sends each document to the topic of its
type keyed by the sender and the document number, converts the order format of
the former ERP to UBL Order 2.1 so that consumers only know one format, and sets
aside what it does not recognise.

`kafka:documents.inbound` → XPath `namespace-uri(/*)` and `local-name(/*)` →
`choice` → `documents.orders`, `documents.despatch-advices`,
`documents.invoices`; legacy `PurchaseOrder` → `xslt-saxon` to UBL Order →
`documents.orders`; anything else → `documents.unrouted`.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: Setting a document aside handles none of its errors, so that a Kafka failure there is retried by the routing route like any other. |
| `routes/configuration-routing-failures.camel.yaml` | error handling `routing-failures`: Kafka unreachable is retried, then left unhandled, so that the consumer stops on the document and reads it again rather than commit past it; a conv... |
| `routes/route-route-document.camel.yaml` | route `route-document`: Reads the type of each XML document from its root element and namespace, and sends it to the topic of its type, keyed by the sender and the documen... |
| `routes/route-unrouted-document.camel.yaml` | route `unrouted-document`: Sets aside a document that is not well-formed or of no known type, as it was received, with the reason, rather than guess where it should go. |
| `xslt/legacy-order-to-ubl-order.xsl` | XSLT stylesheet |
| `application.properties` | configuration, every value overridable per environment |

## Routing

| root | namespace | goes to |
|---|---|---|
| `Order` | `urn:oasis:names:specification:ubl:schema:xsd:Order-2` | `kafka.topic.orders` |
| `DespatchAdvice` | `urn:oasis:names:specification:ubl:schema:xsd:DespatchAdvice-2` | `kafka.topic.despatch-advices` |
| `Invoice` | `urn:oasis:names:specification:ubl:schema:xsd:Invoice-2` | `kafka.topic.invoices` |
| `PurchaseOrder` | `urn:firefly:legacy:order:1` | converted to UBL Order 2.1, then `kafka.topic.orders` |
| anything else | | `kafka.topic.unrouted`, with `x-rejection-reason` |

The key is `<sender endpoint>:<document ID>`, the endpoint id of the seller or
supplier party, so the documents of one sender and one number stay in order. The
header `x-document-type` gives the root name.

UBL keeps the same namespace from 2.0 to 2.3 (`…:Order-2`). The version is in
`cbc:UBLVersionID`, and a router that needs it reads that element with XPath.

## Error handling

| the document | what happens |
|---|---|
| is not well-formed | set aside with the reason `not well-formed XML: …` |
| is of no known type (a UBL Catalogue here) | set aside with the reason `unknown document type: {namespace}name` |
| is a legacy order with a unit that has no UN/ECE code | the stylesheet stops with `error()`; set aside with the reason `conversion failed: unit ROULEAU has no UN/ECE code` |
| cannot be published, Kafka unreachable | retried, then left unhandled, so that with `breakOnFirstError` the consumer does not commit past it and reads it again |

Tested with a UBL Order, a UBL Invoice, a legacy order converted (units `PCE` → `C62`,
`M` → `MTR`, totals computed), a legacy order with an unknown unit, a UBL
Catalogue, and a cut document.

## Things worth knowing

- `breakOnFirstError: true` on the Kafka consumer matters, because without it a record
  whose processing failed is committed and skipped.
- XPath on `local-name()` and `namespace-uri()` does not depend on the prefixes a
  sender chooses.
- The units of the legacy format are mapped in a map of the stylesheet; a unit
  missing from it stops the conversion rather than send an order with a wrong
  quantity.

## Deploying on RMIA Platform

See [How to use](How-to-use).
