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
| custom connector with a replacement rule (JSON Logger…) | the standard element |
| `mule-maven-plugin` 3.x | 4.1.2, build tool only: 3.x does not run under Maven 3.9 |

The runtime is the project's own version, chosen by **preflight**; `bench.py setup work/<app>` installs it.

## Replacing a custom connector

A connector written in-house often comes from a private repository, needs a licence, or has no source any more. A rule rewrites its elements with standard ones. `references/replacements.yaml` holds the rules for everyone (JSON Logger); a project adds its own in `analysis/replacements.yaml`:

```yaml
- id: acme-audit
  namespace: 'http://www\.mulesoft\.org/schema/mule/acme-audit'
  plugin: '.*:acme-audit-connector'
  reason: private connector, posts the event to the audit service
  elements:
    config: remove
    send: '<http:request method="POST" config-ref="Audit" path="/events"><http:body>{>body}</http:body></http:request>'
    audited: unwrap
```

1. Read what the connector really does: its source or its documentation, not its name. Not found: ask the person.
2. Write the rule. What it does not carry over appears after `dropped:` in `ce-adaptations.json`: read each one.
3. **A logger is secondary to business code.** It becomes the ordinary `<logger>` with no approval (`logs: free`): the layout may differ from the original. Message, level, correlation id and masking of sensitive data stay.
4. **Any other connector changes behaviour**: `reason` is required, because the tests then run on the replacement and not on the original. The project becomes non-standard by itself when `adapt` closes. Say it in the step report, under *Worked around*.
5. Useful to other projects: move the rule to `references/replacements.yaml` with the **capitalize** skill.

## Check before going on

1. Read each change in `ce-adaptations.json`. A change that touches behaviour (connector version, removed policy) goes into the final report.
2. `blocked` not empty: code 2. Do not delete the element to move forward; see the **preflight** skill.
3. A connector version was lowered: read the release notes between the two versions.

## A defect of the application

When a run on Mule reveals a defect, reproduce it: that is the standard. If it can lose or duplicate money or data, or makes the application useless, the project is non-standard (`harmful-original`, see the **migrate** skill) and the person chooses: reproduce it, or fix it. A fix is written in `analysis/decisions.yaml` (`id`, `kind: defect fixed`, `file`, `before`, `after`, `reason`) and `adapt.py --force` applies it to the copy, every time. Never edit `mule-ce/` by hand, and never fix without the person's decision: the source stays as it is, and the report names the gap.

Never put real secrets in `--values`. The systems are simulated, any value will do.
