---
name: dataweave-to-jsonata
description: Translates a DataWeave transformation into equivalent JSONata (or XSLT) and verifies on Mule CE that the results are equal. Use for any .dwl script, ee:transform or DataWeave expression to port to Camel, and for any question about the JSONata equivalent of a DataWeave function.
---
# DataWeave to JSONata

## Choose the form

| Input → output | Form |
|---|---|
| JSON → JSON | a `.jsonata` classpath file, `jsonata:mapping/x.jsonata?inputType=JsonString&outputType=JsonString`, plus `&frameBinding=#dw` if it calls `$dw…` |
| XML → JSON | JSON first, then JSONata: `xj:identity?transformDirection=XML2JSON`, or XPath for a few values, or `jacksonXml` |
| JSON → XML | JSONata prepares the structure, then `xj` with an XSLT sheet for names, attributes and namespaces |
| XML → XML | XSLT with `xslt-saxon` |
| CSV, fixed-width text, Avro, multipart | `unmarshal` / `marshal` of the format, with JSONata in between |
| reading one field in a condition | `jsonpath` or `simple`, no file |
| a single value, variable or literal | `setBody`, `setVariable` |

Details on formats and `xj`: `references/formats.md`. Working mappings and sheets: **camel-examples** skill, `find.py search mapping` or `find.py search xslt`.

## Translate

1. Read the script, the modules it imports and the variables it uses (`vars`, `attributes`, `error`, `p()`, `now()`).
2. JSONata sees only the body. If it needs anything else, the route builds an envelope `{"payload": …, "vars": …}` before the call. Do not enable `allowContextMapAll`: it opens the whole Camel context to expressions.
3. Look up **each** function in `references/functions.yaml` (`grep`). These equivalences have been executed on both sides. If a function is missing: write it, add it to the table, run `verify_functions.py` again.
4. `via: java`: a `$dw…` function already provided by `M2cFunctions`. `via: route`: the route takes care of it.
5. One DataWeave script = one JSONata file of the same name, in `src/main/resources/mapping/`. Functions of a shared module are copied: JSONata has no import.

## When JSONata cannot do it

Stop at the first step that works:

1. move the difficult part out of the expression: a data format, a `split`, an `enrich` or a variable set by the route;
2. another transformer of the catalogue: XSLT (grouping, recursion, mixed XML), `xquery`, `smooks` (EDI, copybook), `bindy`, `flatpack`;
3. a generic function added to `M2cFunctions` and to the table, when it would serve other projects (checksum, date calendar, phonetics…);
4. a project Java bean, for **the one value** that is still missing: JSONata keeps the mapping and the bean returns only that value. Never rewrite a whole mapping in Java. Rules: `${CLAUDE_PLUGIN_ROOT}/skills/camel-project/references/java-beans.md`.

## The six traps behind almost every difference

1. **Single-element list**: JSONata returns the bare element. Wrap in `[ ]` any expression that must stay a list.
2. **Null or absent**: DataWeave writes `null` for an absent field, JSONata omits the key. Put `$nn := function($v){ $exists($v) ? $v : null };` at the top and apply it to each optional field.
3. **Rounding and amounts**: `$dwRound`, `$dwMul`, `$dwSum`. Never `$round` or `* 100` on an amount.
4. **`default`**: replaces only null and absent, not 0, `false` or the empty text.
5. **Dates**: `$dwZone`, `$dwDate`, `$dwPlus` as soon as there is a named time zone, an input format or a calculation.
6. **`trim`**: JSONata's `$trim` also collapses inner spaces.

## Prove

For each transformation, compare on the inputs of the test cases **and** on tricky inputs (list with zero, one, several elements; field absent, null, empty):

```bash
python "${CLAUDE_SKILL_DIR}/scripts/verify_transform.py" work/<app>
```

It reads `analysis/transformations.json`: `[{"name", "dwl", "jsonata", "samples": [{"payload", "vars", "envelope"}]}]`. A transformation is finished only when all its samples are equal.

When several people translate in parallel, each one writes its own list and checks it alone with `--part <file>` and its own `--cache`; the full command then runs once on the merged `transformations.json`.

One written another way is declared with `{"dwl", "via", "reason"}`. It is not compared here: make sure that Citrus cases cover its tricky inputs.

The whole table is replayed with `scripts/verify_functions.py`, after a change of Camel or Mule version.

`camel transform dataweave` produces a first DataSonnet version: useful as a second opinion, but it is not our target, and a construct it does not know becomes `null` without an error.
