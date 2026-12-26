# Won deal to ERP invoice by multi-step orchestration with an idempotency key, retries and parking

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

A deal won in the CRM must become an invoice in the ERP, and sales must see the
invoice number on the deal. Three systems, three steps, each of which can fail.
The integration runs the steps in order, retries the whole deal when a system
fails for now, parks it with the reason when a system refuses it, and makes sure
that running a deal again never creates a second customer or a second invoice.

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

## Error handling

| what happens | what the route does |
|---|---|
| the ERP refuses the invoice (422, currency not invoiceable) | parked at once with the ERP's answer; sending it again would get the same refusal |
| the CRM is down when the invoice number is written | the deal is retried `deal.max-redeliveries` times, then parked |
| a deal is retried after the invoice was created | the ERP sees the same `Idempotency-Key` and returns the same invoice |
| a deal is retried after the customer was created | the lookup finds the customer created the first time |
| a lost deal, or any other event | ignored |

### Why each step can run again

Retrying the deal as a whole is simple and safe only because each step is
idempotent. The customer is looked up before it is created, the invoice carries
the deal id as its `Idempotency-Key`, and writing the same invoice number on the
deal twice changes nothing. In a test, a deal whose CRM update kept
failing was retried four times, and the ERP received four invoice requests with
the same key.

### Two kinds of exception

The shared `http-call` turns an answer into one of two exceptions, and the route
configuration treats them differently: `IllegalStateException` is retried,
`IllegalArgumentException` is not. Choosing the exception is choosing the policy.

## Configuration

| property | default | what it is |
|---|---|---|
| `kafka.brokers` / `kafka.topic.deals` / `kafka.group-id` | `localhost:9092` / `crm.deals` / `deal-won-to-erp` | consumed events |
| `kafka.topic.parked` | `crm.deals.parked` | parked deals |
| `erp.url` / `erp.token` | `https://erp.example.internal/erp/v1` / `${ERP_TOKEN}` | ERP API |
| `crm.url` / `crm.token` | `https://api.crm.example/crm/v1` / `${CRM_TOKEN}` | CRM API |
| `deal.max-redeliveries` / `deal.redelivery-delay` / `deal.max-redelivery-delay` | `3` / `2000` / `60000` | retries |

The query string of a call travels in the `CamelHttpQuery` header. Written into
the URL given to `toD`, it got mixed with the endpoint's own options.

## Running it locally

```bash
docker run -d --name nisshi -p 9092:9092 ghcr.io/nisshi-io/nisshi:latest broker --listener-url tcp://0.0.0.0:9092 --advertised-listener-url tcp://localhost:9092 --storage-engine memory://nisshi/
for t in crm.deals crm.deals.parked; do docker exec nisshi /nisshi topic create $t --partitions 1; done
docker run -d --name systems -p 18089:8080 wiremock/wiremock:3.9.1 --global-response-templating
mvn package
ERP_TOKEN=e CRM_TOKEN=c java -Derp.url=http://localhost:18089/erp/v1 -Dcrm.url=http://localhost:18089/crm/v1 -jar target/quarkus-app/quarkus-run.jar
echo '{"value":{"eventId":"e1","type":"deal.won","data":{"id":"D-1","accountId":"ACC-1","amount":12000,"currency":"EUR"}}}' \
  | docker exec -i nisshi /nisshi cat produce crm.deals
```

## Deploying on RMIA Platform

Create the integration from this template, keep the ERP and CRM tokens in
Secret Manager as `ERP_TOKEN` and `CRM_TOKEN`, and watch the parked topic, where a
deal is a sale not invoiced yet.
