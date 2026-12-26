# Mule constructs and their Camel form (YAML)

These are the forms that reproduce **Mule's behaviour**. For a component, a format or a whole sequence, take the matching part of a working project with the **camel-examples** skill, then apply these rules to it.

`✔`: form executed on the bench. The others come from the Camel 4.22 documentation: test them on first use, then mark them.

## HTTP entry with a contract (APIkit) ✔

A single entry, like the `/api/*` listener, then the router:

```yaml
- route:
    id: main
    from:
      uri: platform-http:/api
      parameters: {matchOnUriPrefix: true}
      steps:
        - setVariable: {name: correlationId, simple: {expression: "${header.X-Correlation-ID}"}}
        - to: bean:contract?method=route          # raises APIKIT:*, sets operationId
        - toD: direct:${variable.operationId}
        - to: direct:reply
```

`direct:reply` removes all headers, then sets the status, `Content-Type` and output headers: otherwise the headers received from the caller and the downstream systems go back in the response. The `rest` DSL is not used: its 400, 404 and 405 responses are written before the route and bypass the application's error handlers.

The technical text of a validation error comes from another engine than APIkit's: it always differs. The code and the status do not.

## Global error handler ✔

```yaml
- routeConfiguration:
    onException:
      - onException:
          exception: [java.lang.Exception]
          handled: {constant: {expression: "true"}}
          steps:
            - to: bean:errorInfo?method=describe     # errorType variable, in Mule format
            - to: bean:errorInfo?method=envelope
            - to: "jsonata:mapping/api-error.jsonata?inputType=JsonString&outputType=JsonString"
```

A single `onException`, then a `choice` on `${variable.errorType}` in the order of the `on-error-*`. `on-error-continue` in an inner flow: `onException` of that route with `handled` true, the caller goes on. `on-error-propagate`: run the steps, then `handled` false.

A `routeConfiguration` without an `id` applies to routes that name none; a route with `routeConfigurationId` gets **only** its own.

## sub-flow, flow-ref and errors ✔

A `sub-flow` has no handler: its route carries `routeConfigurationId: failures-go-to-the-caller`. The error then climbs to the calling route. Without this, Camel handles the error in the child route, marks the exchange as "exhausted", and the caller's handler no longer fires.

```yaml
- routeConfiguration:
    id: failures-go-to-the-caller
    errorHandler: {noErrorHandler: {}}
```

A `flow` called by `flow-ref`, on the contrary, keeps its own handler: name nothing, the global configuration applies.

## until-successful ✔

```yaml
- routeConfiguration:
    id: retry            # until-successful
    onException:
      - onException:
          exception: [org.apache.camel.http.base.HttpOperationFailedException, java.io.IOException]
          redeliveryPolicy: {maximumRedeliveries: "{{retry.maxRetries}}", redeliveryDelay: "{{retry.intervalMs}}", logExhausted: "false"}
          continued: {constant: {expression: "true"}}   # not handled: it would stop the caller too
          steps:
            - setHeader: {name: muleErrorAs, constant: {expression: "MULE:RETRY_EXHAUSTED"}}
            - to: bean:errorInfo?method=capture

# the sub-flow route
- to: direct:call-processor-attempt      # a separate route, routeConfigurationId: retry, that holds the block
- to: bean:errorInfo?method=rethrow      # raises MULE:RETRY_EXHAUSTED again in the caller
```

- `maximumRedeliveries` = `maxRetries`: the first attempt comes on top, as in Mule.
- Camel replays only the failed step, Mule replays the whole block. For a block of several steps, put it in a route with `failures-go-to-the-caller` called by the retrying route.
- `exception` lists only what Mule would replay. Mule replays on **any** error of the block: add `java.lang.Exception` if the block does anything other than an HTTP call.

## HTTP call (http:request) ✔

```yaml
- removeHeaders: {pattern: "*"}
- setHeader: {name: Content-Type, constant: {expression: application/json}}
- to: "http:{{host}}:{{port}}{{basePath}}/v1/x?httpMethod=POST&okStatusCodeRange=200-299,400-499&responseTimeout={{timeoutMs}}"
```

- `removeHeaders` first: Camel forwards every header of the message, Mule only the declared ones. Leftover `CamelHttpUri` and `CamelHttpPath` would divert the call.
- `okStatusCodeRange` = `success-status-code-validator`.
- `sendCorrelationId="ALWAYS"`: set `X-Correlation-ID`.
- `target="x"`: `toD` with `variableReceive: x`, the body stays intact.

## raise-error ✔

```yaml
- setProperty: {name: muleErrorType, constant: {expression: "ORDERS:REJECTED"}}
- throwException: {exceptionType: java.lang.IllegalStateException, message: "…"}
```

`error-mapping`: the same `setProperty` in the `onException` of the calling route.

## choice ✔

`when` / `otherwise` with `simple` or `jsonpath`. For a rich DataWeave condition, compute it into a variable with a small JSONata file.

## foreach and parallel-foreach

```yaml
- setVariable: {name: original, simple: {expression: "${body}"}}
- split:
    jsonpath: {expression: "$.items[*]"}
    parallelProcessing: false
    steps: [{to: direct:item}]
- setBody: {variable: {expression: original}}     # foreach returns the original payload
```

`counter` = `${exchangeProperty.CamelSplitIndex}` + 1. In Mule, variables changed inside `foreach` stay visible afterwards; in Camel each element has its own copy: aggregate, or use `loop`. `parallel-foreach`: add `aggregationStrategy` and restore the order. `batchSize`: `collate(n)`.

## scatter-gather

`multicast` with `parallelProcessing: true` and an aggregation that returns `{"0": …, "1": …}`. Prefer a standard strategy (`#class:org.apache.camel.processor.aggregate.GroupedBodyAggregationStrategy`) followed by JSONata to a Java class: example `price-aggregator-api`, route `quote`. When a route fails: `stopOnException: false`, then raise `MULE:COMPOSITE_ROUTING` after the aggregation.

## async

`wireTap: {uri: "direct:x"}`. Copy of the message, isolated errors. Both routes share the reference of the body: if it is a stream, read it first.

## The rest

| Mule | Camel |
|---|---|
| fixed-frequency `scheduler` | `timer:x?period=…`; `startDelay` = `delay` |
| cron `scheduler` | `quartz:x?cron=…&trigger.timeZone=…`, spaces replaced with `+` |
| `vm:publish` / `publish-consume` | `seda:x` / `seda:x?exchangePattern=InOut` |
| `db:select` | `sql:select … where id = :#${variable.id}`; columns: same case as the database |
| `db:insert` with a generated key | `CamelSqlRetrieveGeneratedKeys` header |
| `idempotent-message-validator` | `idempotentConsumer` with a persistent repository, then `filter` on `CamelDuplicateMessage` to raise `MULE:DUPLICATE_MESSAGE` |
| `ee:cache` | `caffeine-cache` with the same key |
| `os:store` / `retrieve` | repository chosen in `dependencies.decisions.yaml` |
| `file:listener` | `file:dir?readLock=changed&move=…` |
| `json:validate-schema` | `json-validator:schemas/x.json` |
| `java:invoke`, `java:new` | first look for a component; otherwise `java-beans.md` |
| `ALWAYS_BEGIN` transaction | `transacted`, with a JTA manager |

## Writing YAML

Same conventions as the examples: one file per route, `route-<id>.camel.yaml`, `configuration-<id>.camel.yaml` for errors, `beans.camel.yaml` for beans; an `id` on every step; a `description` that says why, not what. Only `routes/*.camel.yaml` is loaded: another name is ignored without an error. The short forms above are for reading.

Prefer the canonical form (expanded `expression:`, separate `uri` and `parameters`): `camel validate normalize <file>` produces it. Quote any value that contains `{{`, `: ` or `#`.
