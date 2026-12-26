---
name: bench-env
description: Prepares and drives the migration bench on the local machine, where Mule CE, Camel and the Citrus tests run as plain programs without any container. Use to install the bench, run the tests against Mule or Camel, or diagnose a failed startup.
---
# The bench

```bash
python "${CLAUDE_SKILL_DIR}/scripts/bench.py" setup      # once per machine
python "${CLAUDE_SKILL_DIR}/scripts/bench.py" doctor [work/<app>]
python "${CLAUDE_SKILL_DIR}/scripts/bench.py" run work/<app> mule|camel
```

Needed beforehand: Python 3.10 with PyYAML; on Linux, `sh install.sh` at the root of the toolbox installs them and runs `setup`. `setup` downloads the JDK 17 (Mule) and 21 (Camel, Citrus) that the machine lacks, Mule CE from MuleSoft's public repository, the DataWeave CLI from its GitHub releases, and Maven if there is none, checks their checksums, and prepares the Citrus launcher and the runner that tries Camel transformations (jsonata, xj, xslt-saxon, csv…). Everything goes into `~/.m2c` (`M2C_HOME`), nothing into the toolbox. The `rmia` CLI of RMIA Platform is the exception: when it is absent, its official installer places it in the folder of the user (`--region <name>` for a platform other than platform.rmia.io). One already installed is left as it is.

| Program | Fixed | Changes per project |
|---|---|---|
| Mule CE of the project's version, JDK 8 or 17 | a private copy of the runtime per application | `dist/mule/app.jar` |
| Camel, JDK 21 | | `dist/camel/` (quarkus-app) |
| Citrus 5.2.1, JDK 21 | launcher in `bench/citrus-runner` | `tests/*.yaml`, `runs/` |

`run` starts the application, waits until it is deployed, runs the tests, keeps `app.log` and `citrus.log` in `runs/<id>/`, then stops what it started. Language, time zone and encoding are forced to the same values everywhere (`lib/host.py`), because they change what DataWeave writes.

## The Mule version

Each application runs on the Mule CE of **its own** version: DataWeave, the HTTP connector and error texts change from one version to the next. **preflight** reads it (`app.runtime` of the POM or its parents, else `minMuleVersion`), `setup work/<app>` downloads it once, and several versions live side by side in `~/.m2c`. MuleSoft does not publish every Enterprise patch as CE: the closest release of the same 4.x line is taken, and preflight shows both. The project may be behind production: ask the person, then `preflight.py … --mule <version>`. JDK: 8 up to 4.5, 8 or 17 from 4.6 to 4.8 as the application declares, 17 from 4.9.

## Application settings: `bench/bench.yaml`

```yaml
port: 8081                      # where the application listens, the same for Mule and Camel
env: local
mule:  {processor.host: localhost, processor.port: 9090, processor.protocol: HTTP}
camel: {PROCESSOR_HOST: localhost, PROCESSOR_PORT: 9090}
servers: {processor: 9090}      # optional: another port for a simulated system, without touching the frozen tests
```

Point every downstream address at `localhost`. **On the host nothing isolates the application**: a forgotten property calls the real system. Before the first run, check every address of the configuration, and never use a file of real settings.

## A real database or message queue

First see whether an embedded one is enough (H2, a simulated HTTP service). Otherwise write `bench/services.yaml`, an ordinary Compose file with official images and ports published on `127.0.0.1`: `run` starts it and removes it, volumes included. This is the only use of Docker. A service already installed on the machine does as well; then there is no file.

## Traps

- A port already used stops the run before anything starts. Two applications can run at the same time if all their ports differ.
- If production runs in another language or time zone, note it before the freeze: the baseline would be wrong.
- When `run` fails before the tests, run `pitfalls.py match runs/<id>/app.log` (**capitalize** skill).
