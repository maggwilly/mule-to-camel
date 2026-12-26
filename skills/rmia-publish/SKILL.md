---
name: rmia-publish
description: Sends finished Camel projects from output/ to RMIA Platform with the rmia CLI, once every check is right, and has the platform validate them. Use at the end of a migration, to send projects that were waiting for a sign-in, or when asked to push or publish a migrated project to RMIA.
---
# Publish on RMIA Platform

```bash
python "${CLAUDE_SKILL_DIR}/scripts/publish.py" check --all          # what is ready; contacts nobody
python "${CLAUDE_SKILL_DIR}/scripts/publish.py" push <project>       # or --all; --dry-run to look first
```

The `rmia` CLI is installed by `bench.py setup` when the machine lacks it. The person signs in once, `rmia login` (`rmia login --no-browser` on a server, with a code to confirm elsewhere), then chooses the business unit with `rmia set-bu`. Never sign in for them, nor ask for their password.

`push` sends a project only if the migration is finished with its non-standard points accepted, the frozen tests are intact, every case is green on Camel, the delivery is unchanged, and no secret is written in it. It then creates the private project of the same name, sends the files in one commit, reads them back to compare them, and runs `rmia project validate`. The source is sent and nothing is deployed: a release or an integration is asked for separately.

| Code | Meaning | What to do |
|---|---|---|
| 0 | sent, or already up to date | nothing |
| 1 | refused | read the reason; correct the project, never the check |
| 2 | sent, but the platform reports errors | correct in `work/<project>`, redo the stage `camel`, then `push` again |
| 3 | `rmia` missing, not signed in, no business unit | go on with the next project, and tell the person at the end what to run |

A name already taken by a project this tool did not send, or a project changed on the platform since the last time, is refused: ask the person. The destination of each project is kept in `state.json` and shown in `output/REPORT.md`, which also says when the platform holds an older version.

`pom.xml` is sent as it was tested, without `--regenerate-pom`: a rewritten one would no longer be the one the tests ran on.
