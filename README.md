# Migrate MuleSoft 4 applications to Apache Camel

m2c is a Claude Code plugin that migrates a Mule application to Camel Quarkus, with YAML routes and a fast-jar build. The Citrus tests are written against Mule first. Once they pass there they are frozen, and the Camel project is accepted when it passes the same ones.

## Install

You need Git, and Python 3.10 or later with PyYAML. `setup` downloads Mule CE and the DataWeave CLI into `~/.m2c`, plus JDK 17, JDK 21 and Maven when the machine lacks them. Each file is checked against its checksum. It also installs the `rmia` CLI of RMIA Platform when it is absent, with the official installer. Neither Docker nor a Mule licence is needed.

### Windows

```powershell
winget install -e --id Git.Git
winget install -e --id Python.Python.3.13
winget install -e --id Anthropic.ClaudeCode
```

Open a new terminal, then:

```bash
git clone https://github.com/maggwilly/mule-to-camel.git
cd mule-to-camel
pip install -r requirements.txt
python skills/bench-env/scripts/bench.py setup
python evals/run.py                               # self-check of the toolbox
claude --plugin-dir .
```

### Linux, a VPS for example

```bash
git clone https://github.com/maggwilly/mule-to-camel.git
cd mule-to-camel
sh install.sh                                     # Python and PyYAML if missing (apt or dnf, with sudo), then setup and self-check
curl -fsSL https://claude.ai/install.sh | bash    # Claude Code
claude --plugin-dir .
```

- Tested on Ubuntu 24.04, x86-64. Alpine is not supported because Mule needs glibc.
- Plan 4 GB of memory and 5 GB of disk.
- During a run, the application and the simulated systems listen on every network interface, without authentication. Close their ports to the outside with `sudo ufw default deny incoming`, `sudo ufw allow OpenSSH` and `sudo ufw enable`.
- Start `claude` inside `tmux`, so that a lost connection does not stop a migration.
- While this repository is private, sign in first with `gh auth login`, or add a read-only deploy key.

### Everywhere

To send the migrated projects to RMIA Platform, sign in once with `rmia login` (`rmia login --no-browser` on a server) and choose the business unit with `rmia set-bu`. If your platform is not platform.rmia.io, give its region the first time, `bench.py setup --region eu` or `sh install.sh --region eu`.

To install it for good, type `/plugin marketplace add maggwilly/mule-to-camel` in Claude Code, then `/plugin install m2c@m2c`.

JDKs are searched in the usual folders. Otherwise set `M2C_JAVA17`, `M2C_JAVA21`. `M2C_HOME` moves the caches, `M2C_MULE_HOME` names an existing Mule CE.

## Use

Put the Mule projects in `input/`, then ask Claude Code:

> Migrate the project orders

> Migrate all the projects of input

| Folder | Content |
|---|---|
| `input/<project>/` | the Mule projects, never modified |
| `output/<project>/` | the Camel project of the same name, written once the same tests pass on both |
| `steps/<project>/<stage>.md` | report of each stage, with the work done, the workarounds and the remarks |
| `state.json` | where every project stands; a migration resumes from it |
| `work/<project>/` | analysis, tests, runs and builds |

Projects are migrated one after the other. Each goes through twelve stages, and a standard project needs no approval on the way. When something is out of the ordinary, a batch job or an original that can charge a customer twice for instance, the project is classified as non-standard and waits for you while the others go on. `output/REPORT.md` sums up the folder, and `python skills/migrate/scripts/state.py show` tells where each project stands.

A finished project is then sent to RMIA Platform as a private project of the same name, only if every test is green and nothing has changed since the delivery. Its OpenAPI contract is published in the schema registry. Only the source is sent, nothing is deployed. If nobody was signed in, `python skills/rmia-publish/scripts/publish.py push --all` sends later the projects that were waiting.

To go further, name the projects and the environment:

> Deploy orders in dev and watch its logs

> Expose orders on the gateway of dev

The first request sets up the integration, deploys it and reads its logs. For the second you are shown the address, who could reach it, its protection and its operations, and nothing is published until you accept. `output/REPORT.md` lists what is deployed and the settings that still have no real value.

## Contents

| Folder | Content |
|---|---|
| `skills/` | one skill per know-how, with its scripts |
| `skills/camel-examples/` | working Camel projects, searched before writing a route |
| `agents/` | seven agents with separate rights |
| `bench/` | Citrus launcher, Maven settings for Mule builds |
| `catalog/`, `knowledge/` | Camel Quarkus catalogue, Mule to Camel equivalents, difficulties already met |
| `lib/`, `evals/` | shared code, self-check |

## Limits

- Mule CE does not run Enterprise modules such as batch or the premium connectors. `preflight` reports them.
- So far only HTTP and JSON applications have been migrated. XML, CSV, database and queue patterns are written but have not been run on the bench.
- The bench runs on your machine, without isolation. Check that no address of the application points at a real system.

`input/`, `output/`, `steps/`, `work/` and `state.json` stay out of this repository, because they contain the code and data of the migrated projects.

## Architecture

[docs/architecture.md](docs/architecture.md) describes the bench, with draw.io diagrams.

## Licence

Apache License 2.0, see `LICENSE`. Mule CE is not part of this repository. `setup` downloads it from MuleSoft, under its own licence.
