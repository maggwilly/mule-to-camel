# Format of `analysis/test-cases.yaml`

```yaml
port: 8081                       # the application's listening port
servers:                         # downstream systems, simulated by Citrus
  processor: {port: 9090}        # the host is "localhost" on the bench
cases:
- id: TC-001
  title: approved charge
  covers: ['obligation…', 'contract:POST /charges 201']
  when:
    method: POST
    path: /api/charges
    query: {page: "1"}           # optional
    headers: {Idempotency-Key: idem-0001}
    body: {amount: 10}           # object: JSON; text: sent as is
    contentType: application/xml # default application/json
  backend:                       # expected calls, in order
  - server: processor
    method: POST
    path: /v1/payments
    headers: {Idempotency-Key: idem-0001}   # optional: checked if present
    body: {amount_minor: 1000}              # optional: checked if present
    times: 1                                # identical repetitions
    respond: {status: 201, headers: {}, body: {}, delay: 0}
  - {server: processor, down: true}         # server stopped during the case
  - {server: processor, noCall: true}       # must not be called
  then:
    status: 201
    headers: {X-Correlation-ID: corr-1}
    body: {id: pay-1, at: '@ignore@'}       # full comparison, accepts Citrus validators
    jsonPath: {$.code: CLASS_FULL}          # or a check of a few fields: enough for a business refusal
    # error: true                           # alone: a handled technical error, any 4xx or 5xx, free body
- {id: TC-900, title: row written to the database, covers: ['obligation…'], when: …, then: …, manual: true}   # tests/TC-900.citrus.yaml written by hand
waived:
- {id: 'obligation…', reason: impossible from the outside, the contract validation stops it first}
```

A timeout is tested with a `delay` greater than the application's `responseTimeout`. For retries (`until-successful`), `times` is the number of retries plus one.
