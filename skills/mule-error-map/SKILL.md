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

A handler with `when` is marked `uncertain`: read the expression and decide. For each chain, note the status, code and body returned, with the script that computes them. These values will be **measured** on Mule, not assumed.
