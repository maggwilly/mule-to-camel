---
name: preflight
description: Tells in a few seconds whether a MuleSoft application fits the migration bench and why, or triages a whole portfolio. Use before any migration, to size a batch, or when someone asks which applications can run on Mule CE.
---
# Preflight check

```bash
python "${CLAUDE_SKILL_DIR}/scripts/preflight.py" <application> work/<app>
python "${CLAUDE_SKILL_DIR}/scripts/preflight.py" --all <root folder>
```

| Verdict | Meaning | Next |
|---|---|---|
| `ce` | runs on Mule CE, after adaptation if needed | go on |
| `review` | Enterprise module, batch, domain, unknown module | see below |
| `out` | Mule 3, or a project without flows | leave it out of the batch |

It also chooses the Mule CE to test on, from the project's own version (see **bench-env**). Compare it with production; `--mule <version>` corrects it.

## Standard or not, from the start

Any verdict other than `ce` makes the project non-standard (`out-of-bench`) as soon as the stage closes: a person decides, and the other projects go on. A project that is `ce` can still be non-standard for what it does: the **mule-analyst** agent checks the criteria of the **migrate** skill at this first stage, then again after `map`.

## Handling `review`

1. **Unknown module**: custom connector: write a replacement rule (**mule-ce-adapt** skill). Otherwise find its target in the Camel catalogue, add it with the **capitalize** skill, run again.
2. **Enterprise connector that speaks HTTP** (Salesforce, ServiceNow, NetSuite…): it does not start on CE. The baseline can then come from a run under licence, or from recorded exchanges. Say in the reason what the person can provide.
3. **Batch** (`batch:job`): reserved for Enterprise. Same choice. Do not rewrite the batch to run it on CE: we would test our rewrite, not the original.
4. **Mule domain**: ask for the domain project, it carries shared configurations.

Never extract Enterprise code from Anypoint Studio or an EE runtime to add it to CE: the licence does not allow it, and the rewriting done by **mule-ce-adapt** is enough for transformations.

The verdict reads files without running anything. Only the real startup, at the `adapt` stage, is proof.
