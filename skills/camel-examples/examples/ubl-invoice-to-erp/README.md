# ubl-invoice-to-erp

Receives UBL 2.1 invoices — Peppol BIS Billing 3.0, the format of European
e-invoicing — checks them against the official OASIS schemas and a totals rule
of EN 16931, and records each once in the ERP as JSON.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/beans.camel.yaml` | beans: `receivedInvoices` |
| `routes/configuration-erp-unavailable.camel.yaml` | error handling `erp-unavailable`: An ERP that cannot take the invoice now is asked again; when it still cannot, the invoice is forgotten as received and the sender is told to send i... |
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: The ERP call handles none of its errors, so that the receiving route retries it as a whole and answers for it. |
| `routes/invoices-api.camel.yaml` | REST contract: POST /api/invoices |
| `routes/route-receive-invoice.camel.yaml` | route `receive-invoice`: Checks a UBL invoice against the UBL 2.1 schema and a totals rule of EN 16931, drops one received already, and records the others in the ERP. |
| `routes/route-record-in-erp.camel.yaml` | route `record-in-erp`: Posts the invoice to the ERP with the supplier VAT number and the invoice number as its idempotency key; an ERP that is busy or down is retried by ... |
| `xslt/ubl-invoice-to-erp.xsl` | XSLT stylesheet |
| `xsd/common/` | XML Schema the documents are validated against: 14 files, as published |
| `xsd/maindoc/` | XML Schema the documents are validated against: 1 files, as published |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `erp.url` / `ERP_TOKEN` | `https://erp.example.internal/erp/v1` | ERP API |
| `erp.max-redeliveries` / `erp.redelivery-delay` | `3` / `1000` | retries of the ERP call |
| `quarkus.http.limits.max-body-size` | `20M` | largest invoice accepted, attachments included |

The full documentation is in the wiki of this repository, on the pages Home,
How to use and Enterprise use cases.
