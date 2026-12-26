# xml-content-router

Reads the XML documents of a shared inbound topic, recognises each by its root
element and namespace — UBL Order, DespatchAdvice, Invoice, or the legacy order
format — and sends it to the topic of its type; the legacy order is converted to
UBL Order 2.1 on the way, and anything else is set aside with the reason.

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

| property | default | what it is |
|---|---|---|
| `kafka.topic.inbound` | `documents.inbound` | where documents arrive |
| `kafka.topic.orders` / `despatch-advices` / `invoices` | `documents.orders` / … | one topic per type |
| `kafka.topic.unrouted` | `documents.unrouted` | documents set aside |

The full documentation is in the wiki of this repository, on the pages Home,
How to use and Enterprise use cases.
