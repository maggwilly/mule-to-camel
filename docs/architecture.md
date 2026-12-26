# Architecture of the Mule to Camel migration bench

This document describes the m2c toolbox: its building blocks, the course of a migration, the filters and approvals, the agents, the skills and the folders. Part 1 gives the overview, part 2 the detail.

The diagrams open and can be edited in draw.io: each image has its `.drawio` file of the same name in [`architecture/`](architecture/).

**Colours**: blue, agent or Claude Code; orange, decision of a person; green, check passed; red, refusal; purple, running program; white, file.

# Part 1. High-level architecture

## 1.1 The principle

The original Mule application is the reference. Tests are written and pass on it, they are frozen, then the Camel project is built until **the same tests** pass on it.

Three rules carry everything else:

1. **A script judges, not the agent.** Each stage ends with a gate: `GATE OPEN`, or `GATE CLOSED` with the list of problems.
2. **Whoever writes Camel does not see the tests.** Otherwise the expected answers could be copied.
3. **A person decides what commits the business**: workarounds, test cases, freeze, final result.

## 1.2 The building blocks

![Building blocks](architecture/01-building-blocks.png)

| Block | Role |
|---|---|
| Lead | the Claude Code session that applies the `migrate` skill: it delegates, runs each gate again itself, asks for the approvals |
| Agents | six specialists, each with its own writing rights |
| Skills | nineteen pieces of know-how: a method, scripts, a gate |
| Shared knowledge | Camel Quarkus catalogue, Mule equivalents, pitfalls already met, Camel examples |
| Workspace | the projects, their analysis and their follow-up, as plain files |
| Bench | Mule CE, Camel and Citrus, run as ordinary programs. Docker is only used when a test needs a real database or message queue |

## 1.3 The course of a migration

![The twelve stages](architecture/02-stages.png)

The projects of `input/` are migrated **one after the other**, a single one or all of them. The next one starts when the previous one is finished, or set aside with a reason. After an interruption, `state.json` tells where to resume.

## 1.4 Entry filters and adaptation

![Entry filters and adaptation](architecture/11-entry-filters-and-adaptation.png)

**The Mule version comes from the project.** The toolbox reads `app.runtime` in the POM or its parents, else `minMuleVersion`. It downloads the matching Mule CE and takes the right JDK.

| Mule | JDK |
|---|---|
| up to 4.5 | 8 |
| 4.6 to 4.8 | 17 if the application declares it, else 8 |
| 4.9 and later | 17 |

MuleSoft does not publish every Enterprise patch as CE. The toolbox then takes the closest published release of the same 4.x line and shows both numbers. If production runs another version than the project says, give it with `preflight.py … --mule <version>`.

**Custom connectors are replaced by rules.** JSON Logger becomes the ordinary `logger`. Logs being secondary to business code, their format no longer has to be identical; the message, the level, the correlation identifier and the masking of sensitive data remain. For any other connector, the rule carries a reason and the name of the person who accepts it, because the tests then judge the replacement and not the original.

## 1.5 The folders

![Folders](architecture/09-folders.png)

The toolbox is shared through GitHub. The projects, their data and their follow-up stay on the machine that migrates.

## 1.6 Accounts and access

| Element | Account needed |
|---|---|
| Lead and agents | the one of the Claude Code session. Agents have no account of their own: they are subtasks of that session |
| Scripts, Mule CE, Camel, Citrus | none |
| Connector kept in a private Exchange | Anypoint Maven credentials, unless a rule replaces it |

On a VPS, Claude Code is signed in separately: `/login` for personal use, or an API key in `ANTHROPIC_API_KEY` for a team server. Use a dedicated Linux user, because anyone who can use that Linux account can use the sign-in. No key goes into the repository.

# Part 2. Low-level architecture

## 2.1 A stage, from opening to approval

![Gates and approvals](architecture/03-gates-and-approvals.png)

| Check | Done by | What it prevents |
|---|---|---|
| Gate of the stage | the script of the skill | moving on with a known problem |
| Evidence on disk | `state.py done` | declaring a stage finished without a result |
| Complete report | `state.py done` | leaving "done", "worked around" or "remarks" empty, or writing them in French |
| Human approval | `state.py approve --by` | letting a workaround through in silence |
| Frozen tests | `freeze.py`, hash of each file | changing a test so that it passes |
| Delivery | `state.py`, at `parity` | delivering with an unexplained red test, or overwriting a delivery that was modified |

## 2.2 The twelve stages

| Stage | Agent | Evidence required in `work/<project>/` | Approval |
|---|---|---|---|
| 1. `preflight` | mule-analyst | `analysis/preflight.json` (verdict, Mule version) | |
| 2. `inventory` | mule-analyst | `analysis/inventory.json` | |
| 3. `adapt` | bench-operator | `analysis/ce-adaptations.json`, `dist/mule/app.jar` | |
| 4. `map` | mule-analyst | `flow-map.md`, `errors.json`, `logs.json`, `dependencies.json` | yes |
| 5. `cases` | test-designer | `analysis/obligations.json`, `analysis/test-cases.yaml` | yes |
| 6. `tests` | test-designer | `tests/` | |
| 7. `mule-green` | bench-operator | `runs/`, two green runs | |
| 8. `freeze` | bench-operator | `baseline/LOCK` | yes |
| 9. `contract` | mule-analyst | `contract/openapi.yaml` | |
| 10. `translate` | translator | `analysis/transformations.json`, `analysis/verified-on-mule.json` | |
| 11. `camel` | camel-builder | `camel/pom.xml`, `camel/TRACE.md`, `dist/camel/quarkus-run.jar` | |
| 12. `parity` | bench-operator, then parity-judge if a case is red | `REPORT.md` | yes |

## 2.3 The agents and their sequence

![Sequence of the agents](architecture/04-agent-sequence.png)

| Agent | Role | Writes in |
|---|---|---|
| `mule-analyst` | understands the application: content, flows, errors, logs, dependencies, contract | `analysis/`, `contract/` |
| `bench-operator` | adapts the Mule copy, runs the bench, freezes the tests; fixes neither tests nor routes | `mule-ce/`, `bench/`, `dist/`, `runs/`, `baseline/` |
| `test-designer` | designs the cases and writes the Citrus tests in YAML | `test-cases.yaml`, `obligations.json`, `tests/` |
| `translator` | translates DataWeave and proves that the results are equal | `mapping/`, `xslt/` of the Camel project |
| `camel-builder` | writes the YAML routes; Java as a last resort, justified in `JAVA.yaml` | `camel/`, `dist/camel/` |
| `parity-judge` | finds the single cause of a difference and says who fixes it | nothing, it has no writing tools |

### Independence between the tests and Camel

![Independence of the agents](architecture/05-agent-independence.png)

These prohibitions are instructions given to the agents: no technical lock enforces them yet. The frozen tests themselves are protected by their hash.

## 2.4 The skills

![The skills of each agent](architecture/06-skills-by-agent.png)

| Skill | Main script | Role in the bench |
|---|---|---|
| `migrate` | `state.py` | order of the stages, follow-up, resume, delivery |
| `capitalize` | `pitfalls.py` | recognises a known pitfall in a log, records the new ones |
| `preflight` | `preflight.py` | says whether the bench can take the project, chooses the Mule version, triages a portfolio |
| `mule-inventory` | `inventory.py` | lists the whole content; the other stages read it |
| `mule-flow-map` | `flow_map.py` | draws the flows, lists the branches to test |
| `mule-error-map` | `error_map.py` | links each possible error to its handling and its answer |
| `mule-log-map` | `log_map.py` | records format and loggers, reports sensitive data |
| `camel-dependency-map` | `map_dependencies.py` | gives the Camel equivalent, checked in the official catalogue |
| `raml-to-openapi` | `convert.py` | converts RAML to OpenAPI, or normalises an existing contract |
| `mule-ce-adapt` | `adapt.py`, `build.py` | prepares the copy for Mule CE, replaces custom connectors, builds the JAR |
| `bench-env` | `bench.py` | installs the programs, runs Mule or Camel with the tests |
| `parity-run` | `collect.py` | reads the results and gives the verdict |
| `baseline-freeze` | `freeze.py` | freezes the tests after two green runs, checks their integrity |
| `test-case-design` | `obligations.py` | works out what must be covered and refuses an omission |
| `citrus-author` | `generate.py` | generates the Citrus tests and the simulated systems |
| `dataweave-to-jsonata` | `try.py`, `verify_transform.py` | tries a transformation, compares it with Mule |
| `camel-project` | `scaffold.py`, `pom.py` | creates the project, generates the POM, checks and builds |
| `camel-examples` | `find.py` | finds the part of an example to reuse |
| `parity-diagnose` | none | method to find the cause of a difference |

## 2.5 A run of the bench

![A run of the bench](architecture/07-bench-run.png)

- Language, time zone and encoding are forced, because they change what DataWeave writes.
- `bench.py` only stops what it started. A port in use is reported, never freed by force.
- Nothing isolates the application from the network: all its addresses must point to `localhost` before the first run.

## 2.6 The proof of the transformations

![Proof of the transformations](architecture/08-transformation-proof.png)

| Transformation | Translation |
|---|---|
| JSON to JSON | JSONata file of the classpath |
| XML to JSON | XPath or a Camel component (`xj`…), then JSONata |
| JSON to XML | JSONata, then `xj` |
| XML to XML | XSLT |

The DataWeave CLI answers within seconds during the work. The proof that closes the stage runs on Mule CE, in the version of the project. `--gaps` removes the fields one by one, because JSONata says nothing where DataWeave stops with an error.

## 2.7 The follow-up of a project

![States of a project](architecture/10-project-states.png)

| `state.py` command | Effect |
|---|---|
| `scan` | registers the projects of `input/` |
| `next [project]` | says what to do now; also used to resume |
| `start`, `done` | opens and closes a stage with its report |
| `approve --by` | records the approval of a person |
| `block --reason`, `unblock` | sets a project aside, takes it back |
| `redeliver` | refreshes the documents of a delivery, never its code |
| `show [project]` | shows where the projects stand |

## 2.8 Language and documents

Everything the bench writes is in English: reports, `TRACE.md`, comments, documentation. `state.py` refuses a stage whose documents are in French, and `evals/run.py` checks the toolbox itself. Texts that belong to the application (messages, contract, test data) keep their language.

A delivery holds two documents: `REPORT.md`, the result of the migration, and `TRACE.md`, which Camel route replaces each Mule flow.

## 2.9 What the bench does not prove

- load and response times;
- the policies of the API gateway (quotas, client control);
- the behaviour of the real systems, which are simulated;
- what needs Mule Enterprise, such as `batch`;
- the behaviour of a custom connector, once replaced.
