# Mule constructs and their Camel form (YAML)

These forms give the same **business result** as Mule: the nominal answers, the calls to other systems, their order and their number. The answer to a technical error is Camel's own. For a component, a format or a whole sequence, take the matching part of a working project with the **camel-examples** skill, then apply these rules to it.

`✔`: form executed on the bench. The others come from the Camel 4.22 documentation: test them on first use, then mark them.

## HTTP entry with a contract (APIkit) ✔

Camel serves the contract. `scaffold.py init` writes this file, `routes/api.camel.yaml`:

```yaml
- restConfiguration: {component: platform-http, clientRequestValidation: true}
- rest: {id: api, openApi: {specification: openapi.yaml}}
```

Each operation goes to `direct:<operationId>`, so its route has that name. The base path is the one of `servers` in the contract. With `clientRequestValidation`, `pom.py` adds the extension `openapi-validator`: parameters and body are checked against the schemas, and a wrong request gets 400 with the list of faults before any route runs. An unknown path gets 404, another method 405.

These refusals differ from APIkit's in their text, their structure and sometimes their status. That is accepted: write **no** router, no validator and no class to bring them closer. A level is changed with `camel.rest.validation-levels[<key>] = IGNORE`, as `migration.properties` does for a query parameter that the contract does not declare.

What the entry flow of Mule did for every request (correlation identifier, common variables) goes to the start of the operation's route, or to a `direct:` route they share. The answer goes out through `direct:reply`, which removes all headers, then sets the status, `Content-Type` and the output headers. Without it, the headers of the caller and of the called systems go back in the answer.

## Errors ✔

One `routeConfiguration` without an `id` applies to every route. Use the exceptions Camel raises, grouped by what the caller can do about them:

```yaml
- routeConfiguration:
    onException:
      - onException:                         # no answer: repeated, then "unavailable"
          exception: [java.net.SocketException, java.net.SocketTimeoutException, java.net.UnknownHostException, org.apache.hc.core5.http.NoHttpResponseException]
          redeliveryPolicy: {maximumRedeliveries: "{{retry.maxRetries}}", redeliveryDelay: "{{retry.intervalMs}}"}
          handled: {constant: {expression: "true"}}
          steps: [{to: "direct:unavailable"}]
      - onException:                         # status outside okStatusCodeRange
          exception: [org.apache.camel.http.base.HttpOperationFailedException]
          handled: {constant: {expression: "true"}}
          steps: [{to: "direct:unavailable"}]
      - onException:                         # everything else
          exception: [java.lang.Exception]
          handled: {constant: {expression: "true"}}
          steps: [{log: "request.failed ${exception.stacktrace}"}, {to: "direct:internal-error"}]
```

- Keep the error body that the contract declares, with a fixed text and a status that makes sense (503, 500). Do not reproduce the catalogue of types of the Mule handler, nor its order.
- Do not list `java.io.IOException`: a JSON that cannot be read is one too, and it would be repeated.
- `handled` in a called route also stops the calling route. When the caller must go on (`on-error-continue` in an inner flow), use `continued: true`, or `doTry` / `doCatch` around the call.
- When some steps may fail without stopping the flow, as a compensation or a best-effort call, give the calling route a configuration of its own: `onException` on `java.lang.Exception` with the redelivery policy, `continued: true`, and a step that sets `CamelHttpResponseCode` to 503. Each caller then reads one status and decides. `doTry` around a whole best-effort block covers its mappings too.
- A **business refusal** is part of the application: "class full" is an answer that the caller acts on. Give it its status and its code, as the contract says, with `setBody` and the status, or with JSONata when the called system words it. See `raise-error`.

## sub-flow and flow-ref ✔

One `direct:` route per flow that is called from several places. A sub-flow called once is written in the calling route. The global configuration covers them all; a route with `routeConfigurationId` gets **only** its own.

## until-successful ✔

`redeliveryPolicy` of the `onException` above, with `maximumRedeliveries` = `maxRetries`: the first attempt comes on top, as in Mule. The number of calls and their Idempotency-Key are part of the business result, so they are tested.

- Camel replays only the step that failed, Mule replays the whole block. For a block of several steps, put it in a route with `errorHandler: {noErrorHandler: {}}`, called by the route that retries.
- Mule replays on **any** error of the block. When it also repeats a 5xx, put `HttpOperationFailedException` in the retrying clause; when the status is read after the block, a 5xx is not repeated.

## HTTP call (http:request) ✔

```yaml
- removeHeaders: {pattern: "*"}
- setHeader: {name: Content-Type, constant: {expression: application/json}}
- to: "http:{{host}}:{{port}}{{basePath}}/v1/x?httpMethod=POST&okStatusCodeRange=200-299,400-499&responseTimeout={{timeoutMs}}"
```

- `removeHeaders` first: Camel forwards every header of the message, Mule only the declared ones. Leftover `CamelHttpUri` and `CamelHttpPath` would divert the call.
- `okStatusCodeRange` = `success-status-code-validator`. Leave the 4xx inside it when the route reads them, and the 5xx outside: Camel raises the error by itself.
- Address made of properties only: `to`, never `toD`. With `toD` and a protocol in a property (`{{x.protocol}}://…`), `responseTimeout` is not applied and is sent to the called system as a query parameter.
- Path: put it in the `CamelHttpPath` header and leave the address at `{{basePath}}`. Camel joins the two with a single slash, so a base path of `/` works, and a path built from an identifier needs no `toD`.
- `sendCorrelationId="ALWAYS"`: set `X-Correlation-ID`.
- `target="x"`: `toD` with `variableReceive: x`, the body stays intact.

## raise-error ✔

For a business refusal, answer where it is found: `setBody` with the code and the text, the status in a variable, `direct:reply`, then `stop`. `stop` also ends the routes that called this one, so a shared route can check the answer of a system for all its callers. When a deeper route finds it and several callers handle it, `throwException` with `exceptionType: org.apache.camel.CamelExchangeException` and the code as message, and one `onException` for it that answers.

## Answer of a called system read by a condition

A business code inside an HTTP 200 decides the rest of the flow, and DataWeave is strict about it: `["000"]` or `0` is not `"000"`. A plain JSONata comparison lets both through. Give the classification its own `.jsonata`, test the type with `$type`, read the field with `$lookup`, and send `{"payload":${body}}` so that an empty or cut answer fails too.

Preemptive basic authentication is written on `http`: `authMethod: Basic`, `authUsername`, `authPassword: RAW({{…}})`, `authenticationPreemptive: true`.

JSONata reads an empty answer as an empty object, and a list of one object as the object itself. Before the mapping, refuse a body that is not an object (`${body} !regex '(?s)\s*\{.*'`, then `throwException`) when a wrong answer would then look like a success.

A value chosen by the caller, the correlation identifier first of all, can hold a quote or a backslash. For a JSON text built with `simple`, escape it once at the start of the route, in a variable that carries its own quotes. `quote`, `safeQuote` and `toJson` do **not** escape a text ✔:

```yaml
- setVariable:
    name: correlationJson
    simple: {expression: "${variable.correlationId} ~> ${replace('\\','\\\\')} ~> ${replace('&quot;','\\&quot;')} ~> ${quote()}"}
- setBody: {simple: {expression: '{"code":"…","correlationId":${variable.correlationJson}}'}}
```

## Logs

- The MDC takes `camel.mdc.customProperties`; `customExchangeProperties` fails at startup. The stack trace is `${exception.stacktrace}`, all lower case.
- Start Java with `-Dstdout.encoding=UTF-8`, otherwise accents of the console logs are lost on a machine in another encoding. The bench does it.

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

`multicast` with `parallelProcessing: true` and an aggregation that returns `{"0": …, "1": …}`. Prefer a standard strategy (`#class:org.apache.camel.processor.aggregate.GroupedBodyAggregationStrategy`) followed by JSONata to a Java class: example `price-aggregator-api`, route `quote`. When a route fails: `stopOnException: false`, then raise the error after the aggregation.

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
| `idempotent-message-validator` | `idempotentConsumer` with a persistent repository, then `filter` on `CamelDuplicateMessage` |
| `ee:cache` | `caffeine-cache` with the same key |
| `os:store` / `retrieve` | repository chosen in `dependencies.decisions.yaml` |
| `file:listener` | `file:dir?readLock=changed&move=…` |
| `json:validate-schema` | `json-validator:schemas/x.json` |
| `java:invoke`, `java:new` | first look for a component; otherwise `java-beans.md` |
| `ALWAYS_BEGIN` transaction | `transacted`, with a JTA manager |

## Writing YAML

Same conventions as the examples: one file per route, `route-<id>.camel.yaml`, `configuration-<id>.camel.yaml` for errors, `beans.camel.yaml` for beans; an `id` on every step; a `description` that says why, not what. Only `routes/*.camel.yaml` is loaded: another name is ignored without an error. The short forms above are for reading.

Prefer the canonical form (expanded `expression:`, separate `uri` and `parameters`): `camel validate normalize <file>` produces it. Quote any value that contains `{{`, `: ` or `#`.
