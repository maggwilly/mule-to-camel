---
name: capitalize
description: Turns a difficulty solved during a migration into reusable knowledge, such as a card, a script rule, a catalogue mapping or a new skill. Use whenever an unexpected problem is met or solved on the bench, and to look up whether an error is already known.
---
# Capitalise

The bench serves hundreds of applications: a difficulty must cost only once.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/pitfalls.py" match <log>...   # seen before?
python "${CLAUDE_SKILL_DIR}/scripts/pitfalls.py" open work        # frequent errors without a card, all applications
python "${CLAUDE_SKILL_DIR}/scripts/pitfalls.py" check
```

## Where to store it, most useful first

1. **A script fixes or detects it**: the next person will not even see the problem. Always try this first.
2. **A catalogue line**: `catalog/mule-to-camel.yaml`, `functions.yaml`, `error-types.yaml`, `enterprise-plugins.yaml`. Run the matching check again.
3. **A card** in `knowledge/pitfalls.yaml`: a symptom recognisable in a log, its cause, its fix, the skill concerned. Do this **in every case**, even when a script handles it (`fixed: true`): the card explains why the script does so.
4. **An example** in the **camel-examples** library, when a whole route is worth showing, with the person's agreement.
5. **A sentence in a SKILL.md**, when it is a matter of judgement rather than a rule.
6. **A new skill**, only if the same multi-step method comes back in several projects and fits nowhere else (for example a whole connector: SAP, batch, SOAP).

A Java bean written in two projects for the same need is a difficulty too: turn it into a function of `M2cFunctions`, a template or a pattern, so that the third project writes no Java.

## A good card

- `match` targets the stable error message, without path, project name or line number.
- `cause` says why, `fix` says what to do, one sentence each.
- **No** project data: customer name, address, message extract.
- The fix has been seen working. A hypothesis is not a card.

After a change to a script or a catalogue, run `python evals/run.py` at the plugin root: a rule added for one project must not break another. Everything written in the toolbox is in English.
