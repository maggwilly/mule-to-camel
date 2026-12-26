# deal-won-to-erp

When a deal is won in the CRM, the customer is found or created in the ERP, the
invoice is created there, and the invoice number is written back on the deal.
A refusal is parked at once; a failure is retried, then parked; a retried deal is
never invoiced twice.

```
kafka {{kafka.topic.deals}}, deal.won only
  ──▶ ERP customer by CRM account (found, or created)
  ──▶ ERP invoice, Idempotency-Key = deal id
  ──▶ CRM deal ← invoice number
4xx → parked at once · 5xx/network → retried, then parked on {{kafka.topic.parked}}
```

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-deal-failures.camel.yaml` | error handling `deal-failures`: A refusal from the ERP or the CRM is parked at once, since sending it again would get the same answer; a failure is retried with an exponential bac... |
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: The steps of a deal handle none of their errors, so that the consuming route retries the deal as a whole. |
| `routes/route-consume-deals.camel.yaml` | route `consume-deals`: Takes the won deals from the CRM events and turns each into a customer and an invoice in the ERP, then writes the invoice number back on the deal. |
| `routes/route-create-erp-invoice.camel.yaml` | route `create-erp-invoice`: Creates the invoice of the deal. |
| `routes/route-ensure-erp-customer.camel.yaml` | route `ensure-erp-customer`: Finds the ERP customer of the CRM account, or creates it. |
| `routes/route-http-call.camel.yaml` | route `http-call`: One call to the ERP or the CRM. |
| `routes/route-invoice-won-deal.camel.yaml` | route `invoice-won-deal`: The three steps of a won deal, in order. |
| `routes/route-park-deal.camel.yaml` | route `park-deal`: Puts a deal that could not be invoiced on the parked topic, as it was received, with the reason, for someone to look at and replay. |
| `routes/route-write-invoice-on-deal.camel.yaml` | route `write-invoice-on-deal`: Writes the invoice number on the CRM deal. |
| `mapping/invoice.jsonata` | JSONata mapping |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `erp.url` / `ERP_TOKEN` | `https://erp.example.internal/erp/v1` | ERP API |
| `crm.url` / `CRM_TOKEN` | `https://api.crm.example/crm/v1` | CRM API |
| `kafka.topic.deals` / `kafka.topic.parked` | `crm.deals` / `crm.deals.parked` | topics |

The full documentation is in the wiki of this repository.
