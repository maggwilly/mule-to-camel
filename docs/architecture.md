# Architecture of the Mule to Camel migration bench

m2c migrates Mule applications to Camel and tests the result on the machine where it runs. Part 1 gives the overview of the bench; part 2 goes down to the scripts, the files and the rights of each agent.

Each image has a `.drawio` file of the same name in [`architecture/`](architecture/), which draw.io can open and edit.

In the diagrams, blue stands for Claude Code and its agents, orange for a person's decision and purple for a running program. Green is a passed check, red a refusal, white a file.

# Part 1. High-level architecture

## 1.1 The principle

The original Mule application is the reference. Tests are written against it and frozen once they pass; the Camel project is then built until **the same tests** pass on it.

Everything else follows from three rules.

1. **Scripts judge the work.** Each stage ends with a gate that prints `GATE OPEN`, or `GATE CLOSED` with the list of problems. An agent cannot declare its own work good.
2. **Whoever writes Camel does not see the tests**, since the expected answers could otherwise be copied.
3. **A person is asked only about what is out of the ordinary.** The gates are enough to approve a standard project. One classified as non-standard waits for a person, and the others go on meanwhile.

## 1.2 The building blocks

![Building blocks](architecture/01-building-blocks.png)

| Block | Role |
|---|---|
| Lead | the Claude Code session that applies the `migrate` skill; it delegates, runs each gate again itself and records what is non-standard |
| Agents | six specialists, each with its own writing rights |
| Skills | nineteen, each with a method and, for most, scripts and a gate |
| Shared knowledge | Camel Quarkus catalogue, Mule equivalents, pitfalls already met, Camel examples |
| Workspace | the projects, their analysis and their follow-up, as plain files |
| Bench | Mule CE, Camel and Citrus, run as ordinary programs. Docker is only used when a test needs a real database or message queue |

## 1.3 The course of a migration

![The twelve stages](architecture/02-stages.png)

You can ask for one project or for the whole `input/` folder. In both cases they are migrated **one after the other**. The next one starts when the previous one is finished, set aside with a reason, or waiting for a person because it is non-standard. After an interruption, `state.json` tells where to resume.

## 1.4 Standard and non-standard projects

| | Standard project | Non-standard project |
|---|---|---|
| Approval | automatic, at every stage | a person, on the point that is out of the ordinary |
| When it is known | | at any stage, from the very first |
| Effect on the other projects | | none: the queue goes on |
| Where it is written | final report | final report, with the criterion, the reason and the decision |

The `mule-analyst` agent classifies, from preflight and again after the maps. Scripts detect what the files can prove, and any other agent can report a criterion at its own stage. Section 2.2 gives the criteria.

## 1.5 Entry filters and adaptation

![Entry filters and adaptation](architecture/11-entry-filters-and-adaptation.png)

**The Mule version comes from the project.** `preflight` reads `app.runtime` in the POM or its parents, else `minMuleVersion`, and `setup` downloads the matching Mule CE. That version also decides the JDK.

| Mule | JDK |
|---|---|
| up to 4.5 | 8 |
| 4.6 to 4.8 | 17 if the application declares it, else 8 |
| 4.9 and later | 17 |

MuleSoft does not publish every Enterprise patch as CE. In that case preflight takes the closest published release of the same 4.x line and shows both numbers. If production runs another version than the project says, give it with `preflight.py … --mule <version>`.

**Custom connectors are replaced by rules.** JSON Logger becomes the ordinary `logger`. Logs being secondary to business code, their format no longer has to be identical; the message, the level, the correlation identifier and the masking of sensitive data remain. For any other connector, the rule carries a reason and the project becomes non-standard, because the tests then judge the replacement and not the original.

**The same business, not the same errors.** The nominal answers, the calls to other systems and the business refusals are compared exactly. A technical error only has to be handled. Camel serves the OpenAPI contract with its own `rest` service, refuses the requests that break it, and answers in its own way. No class imitates APIkit or the error types of Mule, and the refusals of the HTTP layer (unknown path, method, media types) are not test cases.

## 1.6 The folders

![Folders](architecture/09-folders.png)

GitHub holds the toolbox. Projects, their data and their follow-up stay on the machine that migrates.

## 1.7 Accounts and access

| Element | Account needed |
|---|---|
| Lead and agents | the one of the Claude Code session. Agents have no account of their own, they are subtasks of that session |
| Scripts, Mule CE, Camel, Citrus | none |
| Sending projects to RMIA Platform | the one of the person, by `rmia login`; the session stays in `~/.rmia`, outside the repository |
| Connector kept in a private Exchange | Anypoint Maven credentials, unless a rule replaces it |

Claude Code is signed in separately on a VPS, with `/login` for personal use or an API key in `ANTHROPIC_API_KEY` for a team server. Use a dedicated Linux user, because anyone who can use that Linux account can use the sign-in. No key goes into the repository.

# Part 2. Low-level architecture

## 2.1 A stage, from opening to approval

![Gates and approvals](architecture/03-gates-and-approvals.png)

| Check | Done by | What it prevents |
|---|---|---|
| Gate of the stage | the script of the skill | moving on with a known problem |
| Evidence on disk | `state.py done` | declaring a stage finished without a result |
| Complete report | `state.py done` | leaving "done", "worked around" or "remarks" empty, or writing them in French |
| Classification | `state.py done`, or `classify` on the report of an agent | letting something out of the ordinary through in silence |
| Decision of a person | `state.py approve --by`, non-standard projects only | going on without the person where one is needed |
| Frozen tests | `freeze.py`, hash of each file | changing a test so that it passes |
| Delivery | `state.py`, at `parity` | delivering with an unexplained red test, or overwriting a delivery that was modified |
| Exposure on a gateway | `deploy.py expose`, with the name of the person and the code of the plan they saw | publishing an API nobody agreed to, or one believed to be protected that answers everybody |
| Publication | `publish.py`, after the delivery | sending an unfinished or modified project, a secret, or overwriting a project of the platform that somebody else wrote or changed |

## 2.2 The criteria of a non-standard project

To widen or narrow a criterion, change `skills/migrate/references/non-standard.yaml`.

| Criterion | Stage | Found by | When |
|---|---|---|---|
| `out-of-bench` | preflight | script | preflight does not answer ce: Mule 3, batch, Enterprise connector, unknown module, no Mule CE of that version |
| `custom-connector` | adapt | script | a custom connector other than a logger is replaced: the tests judge the replacement, not the original |
| `defect-fixed` | adapt | script | the copy fixes a defect of the source: the reference is no longer the original behaviour |
| `unusual-workaround` | map | script | an element has no Camel equivalent and is not in standardWorkarounds below |
| `many-waivers` | cases | script | more than a quarter of the obligations have no test |
| `unproven-transformation` | translate | script | a transformation is written another way than JSONata, xj or XSLT and was not compared with DataWeave |
| `red-on-camel` | parity | script | a test stays red on Camel and is only explained |
| `harmful-original` | any | agent | the original application can lose or duplicate money or data, or expose personal data, whether this is kept or fixed |
| `sensitive-log` | map | agent | a log holds sensitive data and masking it is not obviously right |
| `contract-loss` | contract | agent | the OpenAPI contract cannot say what the RAML said |
| `unstable-reference` | mule-green | agent | two runs on Mule disagree, or a case only passes with a tolerance |
| `frozen-test-wrong` | any | agent | a frozen test must change |
| `too-much-java` | camel | agent | more than three project classes, or one above 60 lines |
| `no-parity` | parity | agent | five attempts on a case without success |
| `other` | any | agent | anything a careful colleague would not decide alone; say what |

Usual workarounds are standard, which covers gateway policies, encrypted properties and JSON Logger. A misleading status or an odd message of the original does not count either. It is reproduced, and the report says so.

When a criterion is met, the stage in progress is finished if possible, then the project pauses and the queue moves to the next one. After `approve` it takes its turn again, and stays automatic until another criterion is met.

Only a person closes a mark. Doing the stage again removes a mark found by a script if its cause is gone, but never one reported by an agent. The marks and the decisions are written at the end of the project's `REPORT.md` and in `output/REPORT.md`, which covers the whole folder.

## 2.3 The twelve stages

| Stage | Agent | Evidence required in `work/<project>/` |
|---|---|---|
| 1. `preflight` | mule-analyst | `analysis/preflight.json` (verdict, Mule version) |
| 2. `inventory` | mule-analyst | `analysis/inventory.json` |
| 3. `adapt` | bench-operator | `analysis/ce-adaptations.json`, `dist/mule/app.jar` |
| 4. `map` | mule-analyst | `flow-map.md`, `errors.json`, `logs.json`, `dependencies.json` |
| 5. `cases` | test-designer | `analysis/obligations.json`, `analysis/test-cases.yaml` |
| 6. `tests` | test-designer | `tests/` |
| 7. `mule-green` | bench-operator | `runs/`, two green runs |
| 8. `freeze` | bench-operator | `baseline/LOCK` |
| 9. `contract` | mule-analyst | `contract/openapi.yaml` |
| 10. `translate` | translator | `analysis/transformations.json`, `analysis/verified-on-mule.json` |
| 11. `camel` | camel-builder | `camel/pom.xml`, `camel/TRACE.md`, `dist/camel/quarkus-run.jar` |
| 12. `parity` | bench-operator, then parity-judge if a case is red | `REPORT.md` |

Publication on RMIA Platform comes after the twelfth stage, done by the lead. It sends the project, publishes the OpenAPI contract in the schema registry, and writes the wiki page of the project: what it does, how to set it up, the remarks of the migration, how to follow it. It is not a stage: without a network or a sign-in the project stays finished in `output/`, the queue goes on, and `publish.py push --all` sends it later. `output/REPORT.md` shows the business unit that received each project and says when it holds an older version.

## 2.4 The agents and their sequence

![Sequence of the agents](architecture/04-agent-sequence.png)

| Agent | Role | Writes in |
|---|---|---|
| `mule-analyst` | works out what the application does, from its flows to its contract, and **classifies the project as standard or non-standard** | `analysis/`, `contract/` |
| `bench-operator` | adapts the Mule copy, runs the bench, freezes the tests; fixes neither tests nor routes | `mule-ce/`, `bench/`, `dist/`, `runs/`, `baseline/` |
| `test-designer` | designs the cases and writes the Citrus tests in YAML | `test-cases.yaml`, `obligations.json`, `tests/` |
| `translator` | translates DataWeave and proves that the results are equal | `mapping/`, `xslt/` of the Camel project |
| `camel-builder` | writes the YAML routes; Java as a last resort, justified in `JAVA.yaml` | `camel/`, `dist/camel/` |
| `parity-judge` | finds the single cause of a difference and says who fixes it | nothing, it has no writing tools |
| `platform-deployer` | deploys a project already sent, watches its logs, publishes it on a gateway once a person agreed | nothing in the project; what it did goes to `state.json` through `deploy.py` |

### Independence between the tests and Camel

![Independence of the agents](architecture/05-agent-independence.png)

So far these prohibitions are only instructions given to the agents, and no technical lock enforces them. A hash does protect the frozen tests.

## 2.5 The skills

![The skills of each agent](architecture/06-skills-by-agent.png)

| Skill | Main script | Role in the bench |
|---|---|---|
| `migrate` | `state.py`, `criteria.py` | order of the stages, follow-up, resume, criteria of non-standard projects, final reports, delivery |
| `capitalize` | `pitfalls.py` | recognises a known pitfall in a log, records the new ones |
| `preflight` | `preflight.py` | says whether the bench can take the project, chooses the Mule version, triages a portfolio; first look for non-standard projects |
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
| `rmia-publish` | `publish.py`, `wiki.py` | sends the delivered project to RMIA Platform, reads it back, has it validated; publishes its contract in the schema registry; writes its wiki page |
| `rmia-deploy` | `deploy.py` | plans the settings, deploys, explains a failure, watches, publishes on a gateway |
| `parity-diagnose` | none | method to find the cause of a difference |

## 2.6 Send, deploy, expose

![Send, deploy, expose](architecture/12-send-deploy-expose.png)

Sending the source is automatic at the end of a migration. A deployment starts only when a person names the projects and the environment.

- A version of a contract never changes in the registry. `publish.py` sends nothing when the content is the same, adds a version when it differs, and leaves alone a schema that somebody else published under that name.
- `wiki.py push` never replaces a page edited on the platform.
- `deploy.py` refuses to deploy without the mandatory settings, or with a secret in clear. It leaves alone an integration that runs somebody else's project, and says when the platform still runs an older commit.
- `watch` reads the state, the restarts and the errors of the logs. When no message went through, it says that nothing more than the start is known.
- The plan of an API names the headers by which the application learns who the caller is. A key or a token does not stop a caller from writing somebody else's identity there, so the gateway must set them.
- An API created with the CLI has no access rule and would answer everybody. A protected API is therefore created without being published. The person adds the rule in the console, then the script publishes and calls the address without credentials. If the answer is not 401 or 403, the API is withdrawn.
- The agreement of a person covers one plan. Another gateway, access point, access or contract gives another code, and needs a new agreement. As with the other rules of the agents, the script checks that a name is given and cannot check who gave it.

## 2.7 A run of the bench

![A run of the bench](architecture/07-bench-run.png)

- Language, time zone and encoding are forced, because they change what DataWeave writes.
- `bench.py` only stops what it started. A port in use is reported, never freed by force.
- Nothing isolates the application from the network, so all its addresses must point to `localhost` before the first run.

## 2.8 The proof of the transformations

![Proof of the transformations](architecture/08-transformation-proof.png)

| Transformation | Translation |
|---|---|
| JSON to JSON | JSONata file of the classpath |
| XML to JSON | XPath or a Camel component (`xj`…), then JSONata |
| JSON to XML | JSONata, then `xj` |
| XML to XML | XSLT |

The DataWeave CLI answers within seconds during the work. The proof that closes the stage runs on Mule CE, in the version of the project. `--gaps` removes the fields one by one, because JSONata says nothing where DataWeave stops with an error.

## 2.9 The follow-up of a project

![States of a project](architecture/10-project-states.png)

| `state.py` command | Effect |
|---|---|
| `scan` | registers the projects of `input/` |
| `next [project]` | says what to do now; also used to resume |
| `start`, `done` | opens and closes a stage with its report |
| `classify --criterion --reason` | marks a project non-standard; `--now` when the stage cannot be finished without a person |
| `approve --by` | records what a person accepts on a non-standard project |
| `block --reason`, `unblock` | sets a project aside, takes it back |
| `redeliver` | refreshes the documents of a delivery, never its code |
| `show [project]` | shows where the projects stand |

## 2.10 Language and documents

Everything the bench writes is in English, down to the comments. `state.py` refuses a stage whose documents are in French, and `evals/run.py` checks the toolbox itself. Texts that belong to the application (messages, contract, test data) keep their language.

`state.py` writes `output/REPORT.md`, the final report of the folder. It gives the class, the status and the test results of each project, then the points a person decides on.

Each delivery holds two documents. `REPORT.md` gives the result of the migration, and `TRACE.md` tells which Camel route replaces each Mule flow.

## 2.11 What the bench does not prove

- load and response times;
- the policies of the API gateway (quotas, client control);
- the behaviour of the real systems, which are simulated;
- what needs Mule Enterprise, such as `batch`;
- the behaviour of a custom connector, once replaced.
