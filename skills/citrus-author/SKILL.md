---
name: citrus-author
description: Writes an application's Citrus tests in YAML from its test cases, with the downstream systems simulated. Use to write, regenerate or fix the Citrus tests of a Mule to Camel migration.
---
# Citrus tests

```bash
python "${CLAUDE_SKILL_DIR}/scripts/generate.py" work/<app>
```

Produces **YAML only**: one `tests/TC-xxx.citrus.yaml` per case, and `tests/servers.yaml`. The launcher is shared and lives in the `m2c/citrus` image.

Always fix `analysis/test-cases.yaml`, then regenerate: a generated file edited by hand would be overwritten.

## When the generator is not enough

Write `TC-xxx.citrus.yaml` by hand, numbered from TC-900, and add the case to `test-cases.yaml` with `manual: true`: the generator then keeps your file, and stops if it is missing. Typical cases: database (`sql`), message queue (`send` / `receive`), dropped file, SOAP call (`soap`). If the need comes back in a second project, add it to the generator.

## Order of the actions

The request is sent with `fork: true`, otherwise Citrus waits for the response before playing the downstream system and the test hangs. Downstream calls are checked in order. For parallel calls (`scatter-gather`), put the `receiveRequest` actions in a `parallel` action.
