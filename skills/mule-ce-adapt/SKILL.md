---
name: mule-ce-adapt
description: Prepares a copy of a Mule 4 application so that it runs on Mule CE without a licence, then builds its JAR (ee:transform, secure-properties, api-gateway, module versions, Java 17). Use when a Mule application must start on the free runtime or when its deployment fails on the bench.
---
# Adapt to Mule CE

DataWeave is part of the free runtime; the `<ee:transform>` element is not. The adaptation therefore keeps the DataWeave scripts **unchanged** and only changes what surrounds them.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/adapt.py" <source> work/<app> [--env local] [--values test-secrets.properties] [--force]
python "${CLAUDE_SKILL_DIR}/scripts/build.py" work/<app>
```

`adapt.py` writes the copy to `mule-ce/` and the list of its changes to `analysis/ce-adaptations.json`. `build.py` produces `dist/mule/app.jar`, the only file the bench changes from one project to the next. Run **mule-inventory** first: the build reads the declared dependencies.

| In the source | In the copy |
|---|---|
| `ee:transform`, script in a file or inline | `set-payload` / `set-variable` with `#[${file::x.dwl}]` |
| several outputs in one transform | temporary variables, then assignment: every output sees the input message |
| `secure-properties:config` | plain properties with test values |
| `api-gateway:autodiscovery` | removed, policies noted |
| `mule-artifact.json` | `requiredProduct: MULE`, Java 17 declared from Mule 4.9 |
| module too recent for the runtime | lowered to its latest compatible version |

## Check before going on

1. Read each change in `ce-adaptations.json`. A change that touches behaviour (connector version, removed policy) goes into the final report.
2. `blocked` not empty: code 2. Do not delete the element to move forward; see the **preflight** skill.
3. A connector version was lowered: read the release notes between the two versions.

## A defect of the application

When a run on Mule reveals a defect, the person chooses: reproduce it, or fix it. A fix is written in `analysis/decisions.yaml` (`id`, `kind: defect fixed`, `file`, `before`, `after`, `reason`) and `adapt.py --force` applies it to the copy, every time. Never edit `mule-ce/` by hand, and never fix without the person's decision: the source stays as it is, and the report names the gap.

Never put real secrets in `--values`. The systems are simulated, any value will do.
