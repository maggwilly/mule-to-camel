# m2c: from MuleSoft 4 to Apache Camel, with proof

A Claude Code plugin that migrates a Mule application to Camel Quarkus (YAML routes, fast-jar) and proves the result: the same Citrus tests first pass on Mule, are frozen, then must pass on Camel.

## Install

You need Git, and Python 3.10 or later with PyYAML. `setup` downloads the rest into `~/.m2c`, with a checksum for each file: Mule CE, the DataWeave CLI, and the JDK 17, JDK 21 and Maven that the machine does not have. No Docker, no Mule licence.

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

- Tested on Ubuntu 24.04, x86-64. Alpine is not supported: Mule needs glibc.
- Plan 4 GB of memory and 5 GB of disk.
- During a run, the application and the simulated systems listen on every network interface, without authentication. Close their ports to the outside: `sudo ufw default deny incoming`, `sudo ufw allow OpenSSH`, `sudo ufw enable`.
- Start `claude` inside `tmux`, so that a lost connection does not stop a migration.
- While this repository is private, sign in first with `gh auth login`, or add a read-only deploy key.

### Everywhere

To install it for good, from Claude Code: `/plugin marketplace add maggwilly/mule-to-camel`, then `/plugin install m2c@m2c`.

JDKs are searched in the usual folders. Otherwise set `M2C_JAVA17`, `M2C_JAVA21`. `M2C_HOME` moves the caches, `M2C_MULE_HOME` names an existing Mule CE.

## Use

Put the Mule projects in `input/`, then ask Claude Code:

> Migrate the project orders

> Migrate all the projects of input

| Folder | Content |
|---|---|
| `input/<project>/` | the Mule projects, never modified |
| `output/<project>/` | the Camel project of the same name, written once the same tests pass on both |
| `steps/<project>/<stage>.md` | for each stage: what was done, what was worked around, remarks, final status |
| `state.json` | where every project stands; a migration resumes from it |
| `work/<project>/` | analysis, tests, runs and builds |

Projects are migrated one after the other. Each goes through twelve stages and stops for your approval at four of them. `python skills/migrate/scripts/state.py show` gives the whole picture.

## Contents

| Folder | Content |
|---|---|
| `skills/` | one skill per know-how, with its scripts |
| `skills/camel-examples/` | working Camel projects, searched before writing a route |
| `agents/` | six agents with separate rights |
| `bench/` | Citrus launcher, Maven settings for Mule builds |
| `catalog/`, `knowledge/` | Camel Quarkus catalogue, Mule to Camel equivalents, difficulties already met |
| `lib/`, `evals/` | shared code, self-check |

## Limits

- Mule CE does not run Enterprise modules (batch, premium connectors): `preflight` reports them.
- Proved so far on HTTP and JSON applications. XML, CSV, database and queue patterns are written but have not been run on the bench.
- The bench runs on your machine, without isolation. Check that no address of the application points at a real system.

`input/`, `output/`, `steps/`, `work/` and `state.json` stay out of this repository: they contain the code and data of the migrated projects.

## Licence

The architecture, with draw.io diagrams (in French): [docs/architecture.md](docs/architecture.md).

Apache License 2.0, see `LICENSE`. Mule CE is not part of this repository: `setup` downloads it from MuleSoft, under its own licence.
