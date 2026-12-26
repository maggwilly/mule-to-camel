---
name: migrate
description: Leads the complete migration of a MuleSoft 4 application to Apache Camel Quarkus, stage by stage, with resume. Use whenever someone asks to migrate, convert or port a Mule application to Camel, to resume a migration already started, or to review the state of a portfolio.
---
# Lead a migration

The rule that holds everything together: **the tests are validated on Mule before the first Camel route is written**, and then they no longer change. Camel is right when it passes those same tests.

**What must be the same is the business**: nominal answers, calls to other systems, business refusals. A technical error must be handled, and Camel answers it in its own way. Accept no Java, and no case, whose only aim is to copy an error of Mule.

## The workspace

```
input/<project>/          Mule projects to migrate, at any depth, never modified
output/<project>/         the Camel project of the same name, written when parity is proved
steps/<project>/<stage>.md   what was done, worked around, remarked, and the final status
work/<project>/           analysis, tests, runs, builds
state.json                where every project stands
```

## Start or resume

```bash
python "${CLAUDE_SKILL_DIR}/scripts/state.py" scan            # register what is in input/
python "${CLAUDE_SKILL_DIR}/scripts/state.py" next [project]  # what to do now
python "${CLAUDE_SKILL_DIR}/scripts/state.py" show [project]  # where are we
```

Run it from the workspace (or with `--root`). Always begin with `next`: it reads `state.json` and resumes at the first unfinished stage, after an interruption too.

**One project or all of them.** Asked for one project: `next <project>` until it is finished. Asked for the whole folder: `next` until it answers that nothing is left. In both cases projects are migrated **one after the other**: a second project does not start while the first is unfinished. A project that waits for a person does not hold the others: `next` goes on with the following one and comes back to it once accepted. Ask nothing in the middle of a folder; at the end, show `output/REPORT.md`, which lists the non-standard projects with what a person must decide. A project that cannot go on for another reason (removed, out of reach) is set aside with `block`.

## The stages

| Stage | Agent | Skills | Finished when |
|---|---|---|---|
| preflight | mule-analyst | preflight | verdict `ce`, or reasons handled |
| inventory | mule-analyst | mule-inventory | gate open |
| adapt | bench-operator | mule-ce-adapt | `dist/mule/app.jar` exists |
| map | mule-analyst | mule-flow-map, mule-error-map, mule-log-map, camel-dependency-map | gates open |
| cases | test-designer | test-case-design | every obligation covered |
| tests | test-designer | citrus-author | Citrus YAML written |
| mule-green | bench-operator | bench-env, parity-run | two green runs on Mule |
| freeze | bench-operator | baseline-freeze | LOCK set |
| contract | mule-analyst | raml-to-openapi | OpenAPI contract, losses decided |
| translate | translator | dataweave-to-jsonata | each transformation equal on its samples |
| camel | camel-builder | camel-project, camel-examples | check green, `dist/camel` exists |
| parity | bench-operator, parity-judge, camel-builder | parity-run, parity-diagnose | every case green, REPORT.md |

For each stage:

1. `state.py start <project> <stage>` opens `steps/<project>/<stage>.md`.
2. Do the stage. Fill in the report as you go: **Done** (with the exact last line of each gate), **Worked around** (no equivalent, what replaces it), **Remarks** (doubts, defects found, decisions and who took them). Write `None` rather than leaving a section empty. A person who was not there must understand it.
3. `state.py done <project> <stage>` checks the evidence and the report, then writes the final status.
4. If the agent reports a criterion of a non-standard project, `state.py classify <project> --criterion <id> --reason "…"`, before `done`. With `--now` when the stage cannot be finished without a person.

**Everything written is in English**: stage reports, `REPORT.md`, `TRACE.md`, comments, reasons given to `block`, whatever language the person speaks. Only texts of the application (messages, contract, data) keep theirs. Write as a colleague who knows the project: exact facts and names, sentences of varied length linked by their logic. Avoid "subject: promise" titles, "not X but Y" turns, a colon in every sentence, and closing formulas. `state.py done` refuses a French document. To correct the documents of a finished project: edit them in `work/<project>/`, then `state.py redeliver <project>`, which refuses any other change.

`state.py` writes the status block and the final status: never edit them, nor `state.json`. Redoing a stage invalidates the following ones, on purpose; their reports say so.

`contract` produces the OpenAPI file, which `cases` uses for its contract obligations. Run `convert.py` before `cases`, whether the source contract is RAML or already OpenAPI, because the file is frozen with the tests; then confirm the stage in its turn.

## After the last stage

When `parity` is closed, send the project to RMIA Platform yourself: `publish.py push <project>` (**rmia-publish** skill), which also publishes the contract in the schema registry, then write its wiki page with `wiki.py push`. You do not delegate this, because you alone have seen every stage and its remarks. It refuses by itself what is not entirely right. It never holds the queue: if nobody is signed in, go on, and at the end of the folder tell the person to run `rmia login`, then `publish.py push --all`.

## Deployment, only when asked

| Work | Agent | Skills | Finished when |
|---|---|---|---|
| send the source, publish the contract, write the wiki page | you, the lead | rmia-publish | read back identical, contract in the registry, page sent |
| deploy and watch | platform-deployer | rmia-deploy | running, watched without error |
| expose on a gateway | platform-deployer | rmia-deploy | published as a person agreed, answer checked |

A person names the projects and the environment. Give them to **platform-deployer**, with the settings already decided. It brings back the settings that lack a value and, for an API, a plan with a code: show the plan to the person exactly as it is and ask whether they accept it, open or protected. Pass on their agreement with their name and that code. Never agree in their place, and never read an agreement to expose in a request to deploy.

A failure that comes from the source goes to **camel-builder**, with the cause found by the deployer.

## Standard or non-standard

**A standard project is approved automatically.** Its gates are enough: nobody is asked anything, and `state.py` writes "approved automatically" at `map`, `cases`, `freeze` and `parity`.

**A non-standard project waits for a person**, at whatever stage it was found, from the very first. The criteria are in `references/non-standard.yaml`:

- `found: script`: `done` checks them by itself in the files of the stage;
- `found: agent`: the agent of the stage reports them, you record them with `classify`. Have **mule-analyst** check them at `preflight` and after `map`, before you close the stage.

The stage in progress is finished, then the project pauses and the queue goes on with the next one. When the person accepts, `state.py approve <project> --by <name>`: the project takes its turn again, and stays standard for everything else until another criterion is met. If they refuse, redo the stage as they say, then record their acceptance.

Only a person closes a mark: record an acceptance only if they gave it in the conversation, for that point. Do not avoid a mark by wording the reason away, and do not mark a project to be on the safe side: a usual difficulty goes under *Remarks*.

The classification is written by `state.py`, never by hand: at the end of the project's `REPORT.md`, and in `output/REPORT.md` for the whole folder. If a criterion turns out to be too wide or too narrow, change the file (**capitalize** skill) and leave the project as it is.

## Delegating

Call the agents of this plugin by their full name (`m2c:translator`). You lead: agents do one stage and report, you run the gate again yourself, write the report of the stage, call `state.py` and talk to the person. Agents never ask for or record an approval.

Give an agent only: the absolute paths of the work folder and the source, the stage, what is already decided, and the exact gate message when it comes back for a correction. Files carry the rest.

In parallel: the maps, and transformations split between several translators, each with its own files. Each translator writes its own list (`analysis/transformations.<n>.json`) and uses its own cache folder; you merge the lists into `transformations.json` and run the full check once. In sequence: projects, and anything that starts an application on the bench.

**The agent that writes Camel never sees the tests, and the one that judges a difference does not write the fix.** When parity fails, `parity-judge` gives the cause without quoting the expected data, then `camel-builder` or `translator` corrects.

If agents are not available, do the stages yourself with the skills, under the same rules.

## Gates

Each script ends with `GATE OPEN` (code 0) or `GATE CLOSED` (code 2) and the list of problems. A closed gate is dealt with, not worked around. When a decision is legitimate, write it in the decisions file named by the script, with its reason.

## When stuck

First run `pitfalls.py match <log>` (**capitalize** skill). If the difficulty is new, solve it, then capitalise it before going on: the bench serves hundreds of applications.

## A large folder

Triage first with `preflight.py --all input`: it tells which projects the bench can take. Say how many are out of reach before starting, and set them aside with their reason.

## REPORT.md

`work/<project>/REPORT.md`, copied into the output, in English. Write: cases passed, dependencies worked around, project Java classes and why no component was enough, accepted differences and by whom (`state.py` adds the classification), properties to provide in production, and what the bench did **not** verify (gateway policies, simulated connectors, load).
