# price-aggregator-api

Asks every supplier for its price at the same time (scatter-gather), waits no
longer than a timeout, and answers with the best offer that can actually be sold,
the others, and the suppliers that did not answer in time.

```
GET /api/prices/{sku} ──▶ multicast, parallel, timeout {{suppliers.timeout}}
   northwind · contoso · fabrikam · tailspin ──▶ each answer in one format (jsonata)
──▶ {"best","offers","missing"}   200, or 503 when no supplier can sell it
```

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

| property | default | what it is |
|---|---|---|
| `suppliers.timeout` | `2000` | ms waited for the suppliers |
| `suppliers.<name>.url` | `https://api.<name>.example` | base URL of each supplier |

The full documentation is in the wiki of this repository.
