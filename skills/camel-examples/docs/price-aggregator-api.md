# Supplier price aggregation API with parallel scatter-gather, a timeout and partial answers

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

One request, several suppliers, each with its own API and format, each with its
own bad days. The API asks them all in parallel, gives up on the slow ones after
a timeout, puts every answer in one format, and returns the best offer that can
be sold, saying which suppliers were left out.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/prices-api.camel.yaml` | REST contract: GET /api/prices/{sku} |
| `routes/route-ask-supplier.camel.yaml` | route `ask-supplier`: Asks one supplier and turns its answer, whatever its format, into an offer in the common format; a supplier that fails gives an offer marked unavai... |
| `routes/route-quote.camel.yaml` | route `quote`: Asks every supplier for its price at the same time, waits no longer than the timeout, and answers with the best available offer and the suppliers t... |
| `mapping/quote.jsonata` | JSONata mapping |
| `mapping/supplier-contoso.jsonata` | JSONata mapping |
| `mapping/supplier-fabrikam.jsonata` | JSONata mapping |
| `mapping/supplier-northwind.jsonata` | JSONata mapping |
| `mapping/supplier-tailspin.jsonata` | JSONata mapping |
| `application.properties` | configuration, every value overridable per environment |

## What the answer says

```json
{
  "sku": "SKU-1",
  "best": {"supplier":"northwind","status":"ok","price":12.5,"currency":"EUR","available":true},
  "offers": [
    {"supplier":"northwind","status":"ok","price":12.5,"currency":"EUR","available":true},
    {"supplier":"fabrikam","status":"unavailable","httpStatus":500},
    {"supplier":"tailspin","status":"ok","price":13.1,"currency":"EUR","available":false}
  ],
  "missing": ["contoso"]
}
```

| supplier | what happened | where it shows |
|---|---|---|
| answered in time, in stock | candidate for `best` | `offers`, `status: ok` |
| answered, out of stock | not a candidate | `offers`, `available: false` |
| answered with an error | not a candidate | `offers`, `status: unavailable` |
| unreachable | not a candidate | `offers`, `status: unreachable` |
| too slow | left out when the timeout falls | `missing` |

The answer comes back in at most `suppliers.timeout` plus the processing time,
whatever the slowest supplier does. Contoso, cheaper but too slow in this
example, does not hold the answer back.

## Adding a supplier

1. Add a `pipeline` to the `multicast` in `routes/route-quote.camel.yaml`, with
   its name and its `suppliers.<name>.url`.
2. Add `mapping/supplier-<name>.jsonata` turning its answer into the common format.
3. Add its name to `suppliers.names`, so that it is reported when missing.

## Configuration

| property | default | what it is |
|---|---|---|
| `suppliers.timeout` | `2000` | ms waited for all suppliers |
| `suppliers.names` | `northwind,contoso,fabrikam,tailspin` | expected suppliers, for `missing` |
| `suppliers.<name>.url` | `https://api.<name>.example` | base URL of each supplier |

## Running it locally, with WireMock as the suppliers

```bash
docker run -d --name suppliers -p 18089:8080 wiremock/wiremock:3.9.1
mvn package
W=http://localhost:18089
java -Dsuppliers.northwind.url=$W/supplier-a -Dsuppliers.contoso.url=$W/supplier-b \
     -Dsuppliers.fabrikam.url=$W/supplier-c -Dsuppliers.tailspin.url=$W/supplier-d -jar target/quarkus-app/quarkus-run.jar
curl http://localhost:8080/api/prices/SKU-1
```

Stub each supplier with its own format, one with `fixedDelayMilliseconds` longer
than the timeout and one answering 500, to see every case.

## Things worth knowing

- A `pipeline` groups steps into one branch of the `multicast`; without it,
  each step would be a branch of its own.
- A property placeholder `{{…}}` in a text that also ends with `}}` confuses the
  placeholder parser; the supplier names are read into a property first.

## Deploying on RMIA Platform

Create the integration from this template, set the supplier URLs for each
environment, keep their credentials in Secret Manager, and publish the API on a
gateway in API Manager.
