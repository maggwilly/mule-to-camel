---
name: migrate
description: Leads the complete migration of a MuleSoft 4 application to Apache Camel Quarkus, stage by stage, with resume. Use whenever someone asks to migrate, convert or port a Mule application to Camel, to resume a migration already started, or to review the state of a portfolio.
---
# Lead a migration

The rule that holds everything together: **the tests are validated on Mule before the first Camel route is written**, and then they no longer change. Camel is right when it passes those same tests.

The source application is never modified. Everything is written in `work/<app>/`.

## Start or resume

```bash
python "${CLAUDE_SKILL_DIR}/scripts/state.py" init work/<app> <path of the application>
python "${CLAUDE_SKILL_DIR}/scripts/state.py" show work/<app>      # where are we
python "${CLAUDE_SKILL_DIR}/scripts/state.py" overview work        # the whole portfolio
```

Always read `show` before acting: a migration resumes at the first unfinished stage.

## The stages

| Stage | Agent | Skills | Finished when |
|---|---|---|---|
| preflight | mule-analyst | preflight | verdict `ce`, or reasons handled |
| inventory | mule-analyst | mule-inventory | gate open |
| adapt | bench-operator | mule-ce-adapt | `dist/mule/app.jar` exists |
| map | mule-analyst | mule-flow-map, mule-error-map, mule-log-map, camel-dependency-map | gates open, **human approval** of the workarounds |
| cases | test-designer | test-case-design | every obligation covered, **human approval** |
| tests | test-designer | citrus-author | Citrus YAML written |
| mule-green | bench-operator | bench-env, parity-run | two green runs on Mule |
| freeze | bench-operator | baseline-freeze | LOCK set, **human approval** |
| contract | mule-analyst | raml-to-openapi | OpenAPI contract, losses decided |
| translate | translator | dataweave-to-jsonata | each transformation equal on its samples |
| camel | camel-builder | camel-project, camel-examples | check green, `dist/camel` exists |
| parity | bench-operator, parity-judge, camel-builder | parity-run, parity-diagnose | every case green, REPORT.md, **human approval** |

After each stage: `state.py done`, then `state.py approve … --by <name>` where approval is required. Record an approval only if the person gave it in the conversation. Redoing a stage invalidates the following ones, on purpose.

`contract` produces the OpenAPI file, which `cases` uses for its contract obligations. When the source contract is RAML, run `convert.py` before `cases`, then confirm the stage in its turn.

## Delegating

Call the agents of this plugin by their full name (`m2c:translator`). You lead: agents do one stage and report, you run the gate again yourself, update `state.py` and talk to the person. Agents never ask for or record an approval.

Give an agent only: the absolute paths of the work folder and the source, the stage, what is already decided, and the exact gate message when it comes back for a correction. Files carry the rest.

In parallel: the maps, and transformations split between several translators, each with its own files. Each translator writes its own list (`analysis/transformations.<n>.json`) and uses its own cache folder; you merge the lists into `transformations.json` and run the full check once. In sequence: anything that starts the same application on the bench.

**The agent that writes Camel never sees the tests, and the one that judges a difference does not write the fix.** When parity fails, `parity-judge` gives the cause without quoting the expected data, then `camel-builder` or `translator` corrects.

If agents are not available, do the stages yourself with the skills, under the same rules.

## Gates

Each script ends with `GATE OPEN` (code 0) or `GATE CLOSED` (code 2) and the list of problems. A closed gate is dealt with, not worked around. When a decision is legitimate, write it in the decisions file named by the script, with its reason.

## When stuck

First run `pitfalls.py match <log>` (**capitalize** skill). If the difficulty is new, solve it, then capitalise it before going on: the bench serves hundreds of applications.

## Several applications

Triage with `preflight.py --all <folder>` and start with the `ce` verdicts. Two benches can run at the same time if their ports differ (`bench/bench.yaml`); Mule takes about one minute and one processor to start, so stay at two.

## REPORT.md

Write: cases passed, dependencies worked around, project Java classes and why no component was enough, accepted differences and by whom, properties to provide in production, and what the bench did **not** verify (gateway policies, simulated connectors, load).
