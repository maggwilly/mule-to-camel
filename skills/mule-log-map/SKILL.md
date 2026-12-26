---
name: mule-log-map
description: Records the log format of a Mule 4 application (log4j2 layout, fields, levels, correlation) and every logger, and flags sensitive data. Use to reproduce the logs in Camel or to check that no secret is logged.
---
# Log map

```bash
python "${CLAUDE_SKILL_DIR}/scripts/log_map.py" <source application> work/<app>
```

The gate closes on a logger that writes the whole message or a sensitive field. Write the decision in `analysis/logs.decisions.yaml`: `{"identifier": keep | mask | remove}`. `mask` and `remove` are standard; keeping sensitive data in clear is for a person (criterion `sensitive-log`).

## A custom logger that was replaced

`logs.json` says `format: free` when a custom logger (JSON Logger) was replaced by the standard one. The Camel project then uses ordinary `log` steps with the default layout: do not spend time copying fields, `tracePoint` or `content`. Keep the message, the level, the correlation id and the masking. `format: same`: the table below applies. If an alert or a dashboard reads these logs, tell the person.

## What must survive

Ask what **reads** these logs: dashboards, alerts, audit. A field nobody reads does not need to be identical; a field used by an alert does.

| Mule | Camel Quarkus |
|---|---|
| `JsonLayout`, `JsonTemplateLayout` | `quarkus-logging-json`, fixed fields through `quarkus.log.console.json.additional-field.*` |
| `PatternLayout` | `quarkus.log.console.format` |
| `correlationId` (MDC) | `camel.main.use-mdc-logging=true`, or a field set by the route |
| hand-written JSON logger | `log` step with the same `event` and the same fields |
| `category` | `loggingLevel` and `logName` of the `log` step |
| `AsyncLogger` | `quarkus.log.console.async.enable=true` |

`logException="false"` has a meaning: Mule does not write the stack trace. Do not bring it back.
