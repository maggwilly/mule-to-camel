---
name: parity-run
description: Runs the Citrus tests against Mule or Camel on the bench and gives a comparable verdict. Use to validate the tests on Mule, check Camel's parity, or read the result of a run again.
---
# Run and judge

`bench.py run` (**bench-env** skill) calls `collect.py` at the end. To read a run again:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/collect.py" work/<app> mule|camel work/<app>/runs/<id>
```

- **On Mule**: a failure is a defect of the test or the bench. Fix the case, never the application.
- **On Camel**: a failure is a defect of Camel. Fix Camel, never the test (**parity-diagnose** skill).

A case that is skipped, missing or never executed counts as a failure. Against Camel, the verdict requires the frozen files to be unchanged.

Report the result as it is: number of green cases, red cases with their cause, what did not run.
