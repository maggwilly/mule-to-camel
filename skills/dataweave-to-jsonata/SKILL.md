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

## The eight traps behind almost every difference

1. **Single-element list**: JSONata returns the bare element. Wrap in `[ ]` any expression that must stay a list.
2. **Null or absent**: DataWeave writes `null` for an absent field, JSONata omits the key. Put `$nn := function($v){ $exists($v) ? $v : null };` at the top and apply it to each optional field.
3. **Rounding and amounts**: `$dwRound`, `$dwMul`, `$dwSum`. Never `$round` or `* 100` on an amount.
4. **`default`**: replaces only null and absent, not 0, `false` or the empty text.
5. **Dates**: `$dwZone`, `$dwDate`, `$dwPlus` as soon as there is a named time zone, an input format or a calculation.
6. **`trim`**: JSONata's `$trim` also collapses inner spaces.
7. **Length and truncation of free text**: DataWeave counts an emoji for 2, JSONata for 1. Use `$dwLen` and `$dwLeft` when a limit applies, and give a sample with an emoji before the limit and one across it.
8. **Missing number in a calculation**: DataWeave stops with an error, JSONata goes on without the value (`$max([capacity - booked, 0])` gives 0). Same for a comparison (`seats <= 0` is false) and a text (`'x' & title`). Check the type and call `$error`; `--gaps` finds these places.

## Try, then prove

While writing, run one side alone, in about a second and without Mule or a Camel project:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/try.py" dw <script.dwl> payload=in.json vars=vars.json --root <Mule src/main/resources>
python "${CLAUDE_SKILL_DIR}/scripts/try.py" camel "xj:identity?transformDirection=XML2JSON" "jsonata:mapping/x.jsonata?inputType=JsonString&outputType=JsonString" --in in.xml --root <Camel src/main/resources>
```

The first uses the official DataWeave CLI, the second the real Camel components (jsonata, xj, xslt-saxon, csv, jackson…). `bench.py setup` installs both.

Then, for each transformation, compare on the inputs of the test cases **and** on tricky inputs (list with zero, one, several elements; field absent, null, empty):

```bash
python "${CLAUDE_SKILL_DIR}/scripts/verify_transform.py" work/<app>          # with the CLI: a few seconds, as often as needed
python "${CLAUDE_SKILL_DIR}/scripts/verify_transform.py" work/<app> --gaps   # each field missing, then null: same result, or an error on both sides
python "${CLAUDE_SKILL_DIR}/scripts/verify_transform.py" work/<app> --mule   # with Mule CE: required once, at the end
```

The CLI has a newer DataWeave than Mule 4.9. It agrees with Mule on the whole function table, but not on CSV output nor on trailing zeros in XML: **Mule CE stays the reference**, and the stage closes on `--mule`. Samples with `attributes`, `error` or `correlationId` can only be compared with the CLI; Citrus cases prove them on Mule.

It reads `analysis/transformations.json`: `[{"name", "dwl", "jsonata" or "steps", "samples": [{"payload", "mime", "vars", "envelope"}]}]`; `--help` gives the details. `steps` is the list of endpoints of a chain, for XML and CSV. A transformation is finished only when all its samples are equal.

When several people translate in parallel, each one writes its own list and checks it alone with `--part <file>` and its own `--cache`; the full command then runs once on the merged `transformations.json`.

A script that only builds the answer of a handled error is not translated: declare it with `"via": "error-answer"` and the route that writes the answer as `reason`.

One written another way is declared with `{"dwl", "via", "reason"}`. It is not compared here: make sure that Citrus cases cover its tricky inputs.

The whole table is replayed with `scripts/verify_functions.py`, after a change of Camel or Mule version.

`camel transform dataweave` produces a first DataSonnet version: useful as a second opinion, but it is not our target, and a construct it does not know becomes `null` without an error.
