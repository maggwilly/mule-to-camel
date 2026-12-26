---
name: rmia-publish
description: Sends finished Camel projects from output/ to RMIA Platform with the rmia CLI, once every check is right, publishes their OpenAPI contract in the schema registry, and writes their wiki page. Use at the end of a migration, to send projects that were waiting for a sign-in, or when asked to push or publish a migrated project to RMIA.
---
# Publish on RMIA Platform

The lead of the migration sends the project once `parity` is closed, and writes its wiki page: it alone has seen every stage. An error of the platform about the source goes back to **camel-builder**.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/publish.py" check --all          # what is ready; contacts nobody
python "${CLAUDE_SKILL_DIR}/scripts/publish.py" push <project>       # or --all; --dry-run to look first
```

The `rmia` CLI is installed by `bench.py setup` when the machine lacks it. The person signs in once, `rmia login` (`rmia login --no-browser` on a server, with a code to confirm elsewhere), then chooses the business unit with `rmia set-bu`. Never sign in for them, nor ask for their password.

`push` sends a project only if the migration is finished with its non-standard points accepted, the frozen tests are intact, every case is green on Camel, the delivery is unchanged, and no secret is written in it. It then creates the private project of the same name, sends the files in one commit, reads them back to compare them, and runs `rmia project validate`. The source is sent and nothing is deployed: that is the work of **platform-deployer** with the **rmia-deploy** skill.

| Code | Meaning | What to do |
|---|---|---|
| 0 | sent, or already up to date | nothing |
| 1 | refused | read the reason; correct the project, never the check |
| 2 | sent, but the platform reports errors | correct in `work/<project>`, redo the stage `camel`, then `push` again |
| 3 | `rmia` missing, not signed in, no business unit | go on with the next project, and tell the person at the end what to run |

A name already taken by a project this tool did not send, or a project changed on the platform since the last time, is refused: ask the person. `--as <name>` sends under another name and remembers it. The destination of each project is kept in `state.json` and shown in `output/REPORT.md`, which also says when the platform holds an older version.

## The contract in the registry

The contract translated from RAML is published in the schema registry of the business unit, where other projects find it. `push` does it after the project; `publish.py contract <project>` or `--all` does it alone.

It is checked by the registry, published, then read back. The first version takes the number written in the contract. A published version **never changes again**: when the contract is the same nothing is sent, and when it differs a new version is added (`--version` chooses its number). A schema of the same name that this tool did not publish is refused: ask whose it is, or use `--as <name>`. The project keeps its own `openapi.yaml`, so a new version in the registry changes nothing in an application that runs.

## The wiki page

```bash
python "${CLAUDE_SKILL_DIR}/scripts/wiki.py" build <project>     # work/<project>/wiki/Migration.md
python "${CLAUDE_SKILL_DIR}/scripts/wiki.py" push <project>      # the same, then sent to the wiki of the project
```

It is a page of its own, titled `Migration`. The platform writes a deployment guide in `Home` when it creates a project, and that one is left as it is. `rmia` 0.22.1 or later is needed.

The page is for the people who will run the project without having seen the migration. The script takes what the files know: operations, what to know before production, settings and how to give them on the platform, environments, commands to follow it, differences with Mule, what was not checked.

Before building it, write `work/<project>/wiki/notes.md` with what only you know, from the *Remarks* of `steps/<project>/`: doubts, defects of the original that were kept, order in which the applications start, whom to ask. A few sentences, without the names of the tests nor secrets. Send the page again after each deployment. A page that somebody edited on the platform is never replaced: carry their changes into `notes.md`, then ask.

Projects are reached only through `rmia` or its MCP server, never with `git` directly. An `rmia` too old for the wiki answers code 3 and leaves the page in `work/`: say so to the person.

## The POM

`pom.xml` is sent as it was tested, without `--regenerate-pom`: a rewritten one would no longer be the one the tests ran on.

`rmia project validate` asks for `camel-quarkus-java-joor-dsl` because of the shared classes in `src/main/java/m2c`. It is a false alarm: Maven compiles them, and the build of the platform passes without it. Read the other errors.
