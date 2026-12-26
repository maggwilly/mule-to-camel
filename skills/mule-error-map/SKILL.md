---
name: mule-error-map
description: Links each possible error of a Mule 4 application to the chain of handlers that processes it and to the response produced. Use to understand Mule error handling, prepare error tests, or write Camel's onException clauses.
---
# Error map

```bash
python "${CLAUDE_SKILL_DIR}/scripts/error_map.py" work/<app>
```

`analysis/errors.json`: for each error, the handlers in the order Mule runs them. The known types per module are in `references/error-types.yaml`; extend that file when a connector is missing.

## How Mule chooses

1. From the closest to the farthest: `try`, flow, calling flow.
2. Inside a handler, the **first** `on-error-*` that matches, in file order.
3. `on-error-continue`: the error stops and the caller sees a success. `on-error-propagate`: the block runs, **then** the error climbs; the caller handles it in turn. One global handler can therefore run twice.
4. The HTTP listener answers with `response` after a `continue`, with `error-response` after a `propagate`.
5. A flow without a handler uses `defaultErrorHandler-ref`. A `sub-flow` never has one.
6. `until-successful` replaces the original error with `MULE:RETRY_EXHAUSTED`. `scatter-gather` replaces it with `MULE:COMPOSITE_ROUTING`.

## To complete

A handler with `when` is marked `uncertain`: read the expression and decide. Then sort the errors, because the two kinds are migrated differently:

- **business refusals**, raised on purpose or read in the answer of a called system, on which the caller acts: note the status and the code, to be **measured** on Mule;
- **technical errors**: note what they stop, what was already done (a charge, a reservation) and whether the call is repeated. Their status and body are not reproduced, Camel answers in its own way.
