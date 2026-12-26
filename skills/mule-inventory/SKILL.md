---
name: mule-inventory
description: Lists exhaustively what a Mule 4 application contains (flows, connectors, configurations, properties, DataWeave, contracts, errors, Maven dependencies) in a JSON file used by the other stages. Use to understand a Mule project or before any migration analysis.
---
# Inventory

```bash
python "${CLAUDE_SKILL_DIR}/scripts/inventory.py" <source application> work/<app>
```

Read the **source** application, not the `mule-ce` copy: the inventory must show what the project really contains.

`analysis/inventory.json` gives each element a stable identifier (`flow/3-choice/1-when`), quoted by the test cases and the traceability. Do not read the whole file: extract the useful part.

## Look by hand at what the script reports

- `unreachable`: flows that nothing calls. Ask whether they are dead before leaving them out.
- `dynamicFlowRefs`: `flow-ref` with a computed name. List the possible values from the data or the properties.
- `properties.undefined`: to be provided at startup. `secure::…` disappears after the CE adaptation.
- `java`: classes of the project. Look at what each one does: often a catalogue component replaces it.
- A `config-ref` not found almost always means a shared Mule domain.

## What the script does not know

The business role of the application, its callers, its downstream systems. Summarise them in about ten lines from the contract, the names and the comments, and mark what is assumed.
