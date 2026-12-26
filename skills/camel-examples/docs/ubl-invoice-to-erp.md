# UBL 2.1 e-invoice intake with XSD validation, an EN 16931 rule in XPath, XSLT 3.0 to JSON and idempotent ERP booking

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

A supplier invoice in UBL 2.1, as a Peppol access point or an e-invoicing
platform delivers it, becomes a supplier invoice in the ERP. The integration
refuses what is not UBL, checks that the totals add up, books each invoice once
even when the sender sends it again, and tells the sender when to come back if
the ERP cannot take it now.

`POST /api/invoices` (XML) → `validator` with the OASIS UBL 2.1 schemas →
XPath for the invoice number, the supplier VAT number and rule BR-CO-15 → idempotent consumer
on *VAT number:invoice number* → `xslt-saxon` to the ERP's JSON →
`POST {{erp.url}}/supplier-invoices` with that key as `Idempotency-Key` → 202.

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

## Error handling

| the invoice | the sender gets |
|---|---|
| is not valid UBL 2.1 (element missing, wrong order, wrong type) | 400 `invoice.invalid`, with the schema errors |
| has totals that do not add up (BR-CO-15: amount with VAT ≠ amount without VAT + VAT) | 422 `invoice.totals` |
| was received already (same supplier VAT number and invoice number) | 200 `duplicate`; the ERP is not called again |
| is refused by the ERP (a 422 for a currency not bookable, an unknown supplier…) | 422 `invoice.refused_by_erp`, with the ERP's reason |
| finds the ERP down or busy (429, 5xx, network) | retried `erp.max-redeliveries` times, then 503 with `Retry-After: 120` |
| is booked | 202 `accepted`, with the ERP's invoice id |

An invoice answered 422 or 503 is forgotten as received. Sent again, once
fixed or once the ERP is back, it is processed and not taken for a duplicate.
Tested with an invoice sent twice (202 then 200, one ERP call), totals off by 10 €,
a missing `IssueDate`, an ERP refusing the currency, an ERP in maintenance, and
the last two sent again.

## The schemas

`xsd/` holds the UBL 2.1 schemas exactly as OASIS publishes them
(`docs.oasis-open.org/ubl/os-UBL-2.1/xsd`), that is `maindoc/UBL-Invoice-2.1.xsd` and
the `common/` schemas it includes. They check the structure; the business rules
of EN 16931 and Peppol (some 150 Schematron rules) are not all checked here —
BR-CO-15 is given as the example of a rule in XPath. A full check runs the
official Schematron, which Camel can do with the `schematron` component.

## The JSON the ERP receives

```json
{"invoiceNumber":"FA-2026-00418","issueDate":"2026-11-20","dueDate":"2026-12-20","typeCode":"380","currency":"EUR",
 "purchaseOrder":"PO-778812","supplier":{"name":"Ateliers Durand SAS","vatId":"FR32412345678","country":"FR"},
 "buyer":{"name":"Firefly Industries SA","vatId":"FR58552987654","country":"FR"},"paymentIban":"FR7630006000011234567890189",
 "lines":[{"line":"1","sku":"BR-INOX-DN50","description":"Bride inox DN50","quantity":25,"unit":"C62","unitPrice":45,"netAmount":1125,"vatRate":20}],
 "totals":{"net":1475,"vat":295,"gross":1770,"payable":1770}}
```

Written by `xslt/ubl-invoice-to-erp.xsl`, XSLT 3.0 run by Saxon, which builds
maps and arrays and writes them with `xsl:output method="json"`.

## Running it locally

```bash
docker run -d --name erp -p 18089:8080 wiremock/wiremock:3.9.1 --global-response-templating
mvn package
ERP_TOKEN=test java -Derp.url=http://localhost:18089/erp/v1 -Duser.language=en -jar target/quarkus-app/quarkus-run.jar
curl -i -H 'Content-Type: application/xml' --data-binary @invoice.xml http://localhost:8080/api/invoices
```

Stub `POST /erp/v1/supplier-invoices` with 201 and an `id`, and one case
answering 422 and one 503, to see each status.

## Things worth knowing

- The schema messages follow the language of the JVM; set `-Duser.language=en` for English messages.
- The memory of received invoices is the bean `receivedInvoices`, 10,000
  entries kept in memory. A restart forgets it, and the ERP's `Idempotency-Key`
  is then what prevents a double booking.
- Invoices often carry the PDF as an embedded attachment, base64 in the XML, which is why
  `quarkus.http.limits.max-body-size` is raised to 20 MB.

## Deploying on RMIA Platform

See [How to use](How-to-use). Publish the API on a gateway in API Manager, with
mutual TLS or a token for the access point that calls it.
