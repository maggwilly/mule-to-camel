---
name: camel-examples
description: Finds, in a library of 28 working Camel Quarkus projects, the exact part to reuse for a need, such as a route, an error configuration, a JSONata mapping, an XSLT sheet or a bean. Use right after a Camel project is created, and before writing any route, choosing component options, or concluding that Java is needed.
---
# Start from a working example

Look here first, before the documentation, the web or a component's source. The projects are in `examples/`; all are YAML routes, without a single Java class.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/find.py" for work/<app>            # best parts for each need of the application
python "${CLAUDE_SKILL_DIR}/scripts/find.py" search multicast aggregate # components, EIPs, formats or plain words
python "${CLAUDE_SKILL_DIR}/scripts/find.py" show payment-file-iso20022 # parts of one example
python "${CLAUDE_SKILL_DIR}/scripts/find.py" list
```

Each result is `file:line`, with the description of the part and the words it matches. **Read only that file**, then the lines of `application.properties` it uses. `docs/<example>.md` explains the choices, when a choice is not clear.

## Search

- Use Camel words: the component (`kafka`, `sql`, `ftp`), the EIP (`split`, `aggregate`, `idempotentConsumer`, `redeliveryPolicy`), the format (`csv`, `xslt`, `mapping`, `xsd`), the language (`xpath`, `groovy`).
- Two or three words at most. A part that matches all of them comes first.
- Nothing found: try the neighbouring need (`ftp` for a secured file drop, `circuitBreaker` for a fallback), then the catalogue and the documentation of the component.

## Reuse

1. Take the **part**, not the project: the steps around the component, its options, its error configuration, its properties.
2. Rename ids, addresses and properties for the application, then run `scaffold.py pom` and `check` (**camel-project** skill): the POM follows the routes.
3. **Mule decides the behaviour.** An example shows how to write a thing, not what the application must do. Remove what Mule did not do: circuit breaker, exponential back-off, validation, extra headers, log fields. Otherwise the frozen tests will fail.
4. For APIkit, errors and `until-successful`, the forms of `patterns.md` win over the examples: they reproduce Mule.
5. The examples target the Camel version of their own POM. For a doubtful option, check `catalog/camel-quarkus.json` and the component's documentation.

Say in your report which part you reused.

## The folder

| Folder | Content |
|---|---|
| `examples/<name>/` | the project; ignore `target/`, which is a build output |
| `docs/` | explanation, use and use cases of each example |
| `fixtures/` | test data and simulated services used by the examples |
| `upstream/pom.js` | how the POMs of the examples are generated; `scaffold.py pom` applies the same rule |

A route written during a migration that no example covers, and that passed its tests, is a candidate for a new example: propose it to the person, without any project data (**capitalize** skill).
