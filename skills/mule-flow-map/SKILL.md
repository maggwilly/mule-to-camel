---
name: mule-flow-map
description: Draws the flows of a Mule 4 application (Mermaid) and lists every branch that tests must cover. Use to explain a Mule project, review its sequence, or prepare test cases.
---
# Flow map

```bash
python "${CLAUDE_SKILL_DIR}/scripts/flow_map.py" work/<app>
```

Writes `analysis/flow-map.md` (overview, then each flow as a tree) and `analysis/branches.json`.

Complete `flow-map.md` with what only a reader can see:

- **Variable scope**: a `sub-flow` and a `flow-ref` share the caller's variables; `async`, `vm` and `batch` work on a copy.
- **Payload lost or kept**: `foreach` returns the original payload; `target` stores the response in a variable and leaves the payload intact.
- **Order**: `scatter-gather` and `parallel-foreach` return an indexed result, not the arrival order.
- **`flow` versus `sub-flow`**: only a `flow` has its own error handler, including the default one.

A component unknown to the script appears in the tree without a branch. If it decides anything, add the rule to the script (**capitalize** skill).
