# rest-to-https

A synchronous REST API that answers each request by calling an external system
over HTTPS, behind a circuit breaker, and reshapes the answer with JSONata.

```
GET /api/customers/{customerId}
  ──▶ choice          id is not a number            → 400
  ──▶ circuitBreaker  GET {{customers.api.url}}/users/{id}   (timeout, MicroProfile Fault Tolerance)
        onFallback    failure, timeout or open circuit → 503
  ──▶ choice          200 → jsonata reshape · 404 → 404 · other 4xx → 502
```

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/customers-api.camel.yaml` | REST contract: GET /api/customers/{customerId} |
| `routes/route-get-customer.camel.yaml` | route `get-customer`: Answers a customer lookup by calling the customer system over HTTPS, behind a circuit breaker, and reshaping its answer. |
| `routes/route-look-up-customer.camel.yaml` | route `look-up-customer`: Calls the customer system. |
| `mapping/customer.jsonata` | JSONata mapping |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `customers.api.url` | `https://jsonplaceholder.typicode.com` | base URL of the customer system |
| `customers.api.timeout` | `3000` | ms before a call counts as failed |
| `customers.breaker.calls` | `5` | calls looked at before the breaker can open |
| `customers.breaker.failure-ratio` | `50` | % of failed calls that opens it |
| `customers.breaker.open-for` | `30000` | ms it stays open before trying again |

Build with `mvn package`, run with `java -jar target/quarkus-app/quarkus-run.jar`,
then `curl http://localhost:8080/api/customers/1`.

The full documentation — every route, every failure and what the caller gets,
how to test them — is in the wiki of this repository.
