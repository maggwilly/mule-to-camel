---
name: parity-diagnose
description: Finds why a test that is green on Mule is red on Camel and how to correct Camel, without ever touching the test. Use when a parity run fails or when a result differs between Mule and Camel.
---
# Understand a difference

1. **Known cards**: `pitfalls.py match runs/<id>/app.log runs/<id>/citrus.log` (**capitalize** skill).
2. **Locate** the difference, from the outside in:

| What Citrus says | Where to look |
|---|---|
| no response, connection refused | Camel startup, port, `app.log` |
| downstream call never received | contract validation, system address, condition of a `choice` |
| downstream call received but different | JSONata of the request, forwarded headers |
| a success where an error is expected, or the reverse | `onException`, `okStatusCodeRange`, validation level of the contract |
| different status of a business refusal | the route that answers it |
| different body, right status | JSONata of the response |
| too many or too few calls | `maximumRedeliveries`: number of retries, on top of the first attempt |
| timeout | `fork`, blocking call, delay between retries |

3. **Isolate**: for a transformation, replay the exact input with the verifier of the **dataweave-to-jsonata** skill rather than the whole application.
4. **Correct Camel**, rebuild, run the **whole** suite again: one fix often breaks something else.
5. **Capitalise** if the cause can occur elsewhere.

A technical error only has to be handled: its status and its body are not a difference to correct.

A difference is not a reason to write Java: the cause is almost always an option, a header, a handler or an expression.

At most five attempts per case. Then stop: the project is non-standard (`no-parity`). Give for the person: the exact difference, the probable cause, the options (reproduce, accept, change component).

Forbidden: changing a test or an expected value, adding `@ignore@`, hard-coding an expected value, handling a special case based on the test data.

A difference that the person accepts is written in REPORT.md with their name and reason. The case stays red in the results.
