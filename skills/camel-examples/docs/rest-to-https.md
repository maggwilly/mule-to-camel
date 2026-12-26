# REST API over an HTTPS backend, with a circuit breaker

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

A contract you own, served by the integration, answered by a system you do not
own. The integration validates the request, calls the backend over HTTPS behind
a circuit breaker, maps the answer to its own model, and turns every way the
backend can fail into an HTTP status the caller can act on.

## Routes

| route | from | role |
|---|---|---|
| `customers-api` (`rest:`) | `GET /api/customers/{customerId}` | the contract; hands over to `direct:get-customer` |
| `get-customer` | `direct:get-customer` | validates the id, calls the lookup, returns only the status and `Content-Type` |
| `look-up-customer` | `direct:look-up-customer` | the HTTPS call behind the circuit breaker, and the mapping |

The REST DSL is code-first. To publish the API from a contract instead, replace
the `rest:` block with `rest: openApi: specification: api/<file>.json` and keep
the routes, whose `direct:` names become the `operationId`s.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/customers-api.camel.yaml` | REST contract: GET /api/customers/{customerId} |
| `routes/route-get-customer.camel.yaml` | route `get-customer`: Answers a customer lookup by calling the customer system over HTTPS, behind a circuit breaker, and reshaping its answer. |
| `routes/route-look-up-customer.camel.yaml` | route `look-up-customer`: Calls the customer system. |
| `mapping/customer.jsonata` | JSONata mapping |
| `application.properties` | configuration, every value overridable per environment |

## Error handling

| what happens | where it is handled | the caller gets |
|---|---|---|
| id is not a number (`abc`, `1 or 1`) | `choice` `!regex '^[0-9]{1,10}$'`, before any call | `400 {"error":"customer_id.invalid"}` |
| backend answers 404 | `choice` on `CamelHttpResponseCode` | `404 {"error":"customer.not_found"}` |
| backend answers another 4xx | `choice`, `range '400..499'` | `502 {"error":"customer_system.refused","status":…}` |
| backend answers 5xx | `filter` → `throwException`, counted by the breaker | `503 {"error":"customer_system.unavailable"}` |
| backend unreachable, TLS error | exception inside `circuitBreaker` | `503` |
| backend slower than `customers.api.timeout` | breaker timeout | `503` |
| breaker open (too many failures) | `circuitBreaker` short-circuits, no call made | `503`, in milliseconds |

`throwExceptionOnFailure: false` keeps the backend's status in
`CamelHttpResponseCode`, so a 404 is an answer and not a failure, and it does not
count against the breaker. Only 5xx, network errors and timeouts do.

With the defaults, five calls are looked at; if half of them fail the breaker
opens for 30 s, then lets one call through to test the backend
(`successThreshold: 1`).

## Configuration

| property | default | what it is |
|---|---|---|
| `customers.api.url` | `https://jsonplaceholder.typicode.com` | base URL of the customer system |
| `customers.api.timeout` | `3000` | ms before a call is abandoned and counted as failed |
| `customers.breaker.calls` | `5` | `requestVolumeThreshold`: calls looked at before the breaker can open |
| `customers.breaker.failure-ratio` | `50` | `failureRatio`: % of failures that opens it |
| `customers.breaker.open-for` | `30000` | `delay`: ms the breaker stays open |
| `camel.rest.component` | `platform-http` | the HTTP server the contract is served on |
| `quarkus.http.port` | `8080` | port |

## What the mapping does

`src/main/resources/mapping/customer.jsonata` keeps the fields this API exposes
and flattens the nested ones:

```json
{ "customerId": "1", "name": "Leanne Graham", "email": "Sincere@april.biz",
  "phone": "1-770-736-8031 x56442", "company": "Romaguera-Crona", "city": "Gwenborough" }
```

## Running it locally

```bash
mvn package
java -jar target/quarkus-app/quarkus-run.jar
curl -i http://localhost:8080/api/customers/1      # 200, the mapped customer
curl -i http://localhost:8080/api/customers/999    # 404
curl -i http://localhost:8080/api/customers/abc    # 400
```

To see the breaker open, point it at an address nothing listens on and call it
a few times. The first calls fail on the connection, then `circuit breaker is
open` is logged and the answers come back immediately.

```bash
java -Dcustomers.api.url=https://localhost:1 -jar target/quarkus-app/quarkus-run.jar
for n in 1 2 3 4 5 6 7 8; do curl -s -o /dev/null -w "%{http_code} %{time_total}s\n" http://localhost:8080/api/customers/1; done
```

## Things worth knowing

- **Caller headers are not forwarded.** `removeHeaders "*"` (keeping
  `customerId`) runs before the call, so the caller's `Authorization` never reaches
  the backend. Add the backend's own credentials explicitly if it needs them.
- **`Accept-Encoding: gzip` is set on purpose.** Without it the HTTP client
  offers Brotli, the backend may answer in Brotli, and decoding it needs a
  native library the runtime may not load (`UnsatisfiedLinkError` in
  `brotli4j`).
- **No OGNL in the expressions.** `${exception.statusCode}` or
  `${body.length()}` need the `bean` language, which is not in the build. The
  routes read headers and properties by name instead.
- The circuit breaker extension in the Quarkus platform is MicroProfile Fault
  Tolerance (`faultToleranceConfiguration`); Resilience4j is not available there.

## Deploying on RMIA Platform

Create the integration from this template, set `customers.api.url` for each
environment, and expose it on a gateway in API Manager. If the backend needs
credentials, store them in Secret Manager and reference them as properties
rather than writing them in `application.properties`.
