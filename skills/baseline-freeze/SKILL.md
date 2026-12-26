---
name: baseline-freeze
description: Freezes the tests validated on Mule as the migration's acceptance criteria, with hashes and an integrity check. Use after two green runs on Mule, or to verify that nobody has changed the tests.
---
# Freeze the baseline

```bash
python "${CLAUDE_SKILL_DIR}/scripts/freeze.py" lock   work/<app>
python "${CLAUDE_SKILL_DIR}/scripts/freeze.py" verify work/<app>
```

`lock` requires every obligation to be covered or waived with a reason, then two green and identical runs against Mule with exactly the files present. Two, because an unstable test would later send the search for Camel differences in the wrong direction.

Before freezing, ask for the person's approval and show them: the number of cases, the waived obligations with their reasons, and the Mule defects that the tests reproduce.

After the freeze, a test changes only if the person agrees that it is wrong. Then: delete `baseline/LOCK`, fix the test, redo both Mule runs, freeze again. Never do it because Camel fails.
