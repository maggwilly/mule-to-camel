# m2c: from MuleSoft 4 to Apache Camel, with proof

A Claude Code plugin that migrates a Mule application to Camel Quarkus (YAML routes, fast-jar) and proves the result: the same Citrus tests first pass on Mule, are frozen, then must pass on Camel.

## Install

You need Git, Python 3.10 or later, a JDK 17 (Mule) and a JDK 21 (Camel, tests). No Docker, no Mule licence. On Windows:

```powershell
winget install -e --id Git.Git
winget install -e --id Python.Python.3.13
winget install -e --id Microsoft.OpenJDK.17
winget install -e --id Microsoft.OpenJDK.21
winget install -e --id Anthropic.ClaudeCode
```

Open a new terminal, then:

```bash
git clone https://github.com/maggwilly/mule-to-camel.git
cd mule-to-camel
pip install -r requirements.txt
python skills/bench-env/scripts/bench.py setup    # downloads Mule CE, the DataWeave CLI, and Maven if absent, into ~/.m2c
python evals/run.py                               # self-check of the toolbox
claude --plugin-dir .
```

To install it for good, from Claude Code: `/plugin marketplace add maggwilly/mule-to-camel`, then `/plugin install m2c@m2c`.

JDKs are searched in the usual folders. Otherwise set `M2C_JAVA17`, `M2C_JAVA21`. `M2C_HOME` moves the caches, `M2C_MULE_HOME` names an existing Mule CE.

## Use

> Migrate the Mule application in C:\projects\orders

The `migrate` skill leads twelve stages and stops for your approval at four of them. Everything is written in `work/<app>/`; the source application is never modified. To sort a whole portfolio first: `python skills/preflight/scripts/preflight.py --all <folder>`.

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

`work/` stays out of Git: it contains the code and data of the migrated projects.

## Licence

Apache License 2.0, see `LICENSE`. Mule CE is not part of this repository: `setup` downloads it from MuleSoft, under its own licence.
