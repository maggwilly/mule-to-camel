---
name: test-case-design
description: Establishes the test cases of a Mule application from its branches, errors and contract, and checks that everything is covered. Use to identify the test cases of a Mule project, complete a coverage, or prepare the acceptance criteria of a migration.
---
# Test cases

```bash
python "${CLAUDE_SKILL_DIR}/scripts/obligations.py" list  work/<app> --contract <openapi>   # what must be covered
python "${CLAUDE_SKILL_DIR}/scripts/obligations.py" check work/<app>                        # what is missing
```

Write `analysis/test-cases.yaml` (format: `references/test-cases.md`). Each obligation is quoted by a case (`covers`) or left out with a real reason (`waived`).

## Design

- **Black box only**: what a caller or a downstream system can observe. Nothing about Mule's internals, otherwise the test would mean nothing for Camel.
- **One case, one intention.** The title states the behaviour, in the project's language.
- The body sent to the downstream system matters as much as the response: that is where transformation differences hide.
- An expected value comes from a **measurement on Mule**, then a review. If Mule has a defect, note it and ask: reproduce it or fix it?

## Error cases

The aim is the same business result as Mule. Camel answers technical errors in its own way, and nobody aligns it with Mule.

| Situation | Case | Expected |
|---|---|---|
| Nominal flow, calls to other systems, number of attempts | yes | everything, exactly |
| Business refusal that the caller acts on: class full, payment declined | yes | status and code; the text when wording it is the job of the application |
| Request that breaks the contract: field, format, missing header | a few, one per kind | `then: {error: true}`, and the systems behind are not called |
| Called system down, slow, in 5xx, or with an unreadable answer | yes | `then: {error: true}`, and the calls really made |
| Unknown path, method not allowed (405), media types (406, 415) | **no** | they belong to the HTTP layer; Camel may not check them all |

`then: {error: true}` means any 4xx or 5xx, with a free body. `obligations.py` lists nothing for the last row and refuses such a case. It also refuses an exact status for a technical error.

## Data that reveals differences between DataWeave and JSONata

Put it in the nominal cases, not aside:

- lists with zero, one and several elements;
- field absent, null, empty, zero, `false`: five different values;
- amounts such as 1.255 or 0.1 + 0.2, exact half (12.5), negative;
- text with accents, multiple spaces, quotes;
- dates around a clock change, end of month, time zone other than UTC;
- unknown value in an enumeration.

A transformation that is not written in JSONata (XSLT, data format, Java bean) is proved by these cases alone: give it at least one nominal case and one tricky case.

## Reading the project's MUnit tests

They provide data and intentions, not a truth: they may never have run.

## Acceptable differences to declare from the start

The order of JSON keys, the case of headers, a timestamp, a generated identifier. Check only their presence and shape (`@ignore@`, `@matches(...)@`).
