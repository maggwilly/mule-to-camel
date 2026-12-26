---
name: camel-project
description: Writes the Apache Camel Quarkus project (fast-jar, YAML routes) equivalent to an analysed Mule application, with the contract served by Camel, its errors, retries and logs, and as little Java as possible. Use to translate Mule flows into Camel routes or to create the target project of a migration.
---
# Camel Quarkus project

```bash
python "${CLAUDE_SKILL_DIR}/scripts/scaffold.py" init  work/<app>
python "${CLAUDE_SKILL_DIR}/scripts/scaffold.py" pom   work/<app>
python "${CLAUDE_SKILL_DIR}/scripts/scaffold.py" check work/<app>
python "${CLAUDE_SKILL_DIR}/scripts/scaffold.py" build work/<app>
```

Every new project starts from `templates/blank`: `init` copies it, names it, adds the contract, the REST service that serves it and the settings of `templates/migration.properties`.

Then run the **camel-examples** skill (`find.py for work/<app>`) and write from the parts it names, rather than from memory or from the web.

## The POM is generated

Never edit `pom.xml`. `scripts/pom.py` writes it as the examples' own `pom.js` does: observability, components, libraries, `yaml-dsl`, image, around the frame of `templates/blank/pom.xml`.

- Components come from the routes: schemes, data formats, languages, `circuitBreaker`, `rest`.
- What the routes cannot show goes into `dependencies` of `camel/.camel.json`: `camel:<extension>` or `mvn:<group>:<artifact>[:<version>]`. Typical case: the JDBC driver (`mvn:io.quarkus:quarkus-jdbc-postgresql`).
- No version for what the Quarkus platform manages. `check` refuses a POM that differs from the generated one.

The HTTP entry is `routes/api.camel.yaml`: Camel serves the contract (`rest` with `openApi`) and validates the requests. No class does it, and none translates errors. The only shared class is `M2cFunctions` (`#dw`), JSONata functions aligned with DataWeave, added when a `.jsonata` calls `$dw…` (run `init` again to add it).

## Writing

1. One route per flow or sub-flow, one file each, in `src/main/resources/routes/route-<id>.camel.yaml`. A file that does not end in `.camel.yaml` is not loaded. Route of an operation: `direct:<operationId>`.
2. Follow `references/patterns.md`: each Mule construct has its Camel form there.
3. Errors: handle every one of them with Camel's own means, `onException` on the exceptions Camel raises. The caller gets a clear error, whose status and body may differ from Mule's. Do not rebuild Mule's error types. Business refusals keep the status and the code of the contract.
4. Transformations: **dataweave-to-jsonata** skill, in `src/main/resources/mapping/` (JSONata) and `xslt/`. No transformation inside the route YAML.
5. Keep `camel/TRACE.md`, in English: a table `| Mule flow | Camel route | Remarks |` with each Mule flow name in backquotes, then its Camel route or the reason why there is none. `check` requires it.
6. Properties: same names as in Mule. Secrets through environment variables only.

## Java is the last resort

The target is a project with **no class of its own**. Before writing one, go down this list and stop at the first step that works:

1. a component or data format of `catalog/camel-quarkus.json`;
2. an EIP or a route option (`split`, `aggregate`, `enrich`, `multicast`, `idempotentConsumer`, `onException`…);
3. the same need in the **camel-examples** library: none of its projects contains a Java class;
4. an expression language: `simple`, `jsonpath`, `xpath`, a `.jsonata` file, an XSLT sheet;
5. two of these chained: a data format, then JSONata, then a data format;
6. a bean declared in `beans.camel.yaml`: an existing library class, or a short script that only builds a connection or a key;
7. a Java class, small and without side effects. Read `references/java-beans.md` first.

`check` refuses a class that `camel/JAVA.yaml` does not justify, that calls HTTP, SQL, files or a queue itself, or that no route uses. Do not hide business logic in a `groovy` script to get around the rule.

Read `analysis/` and the source, **not** the tests: a route written from the expected data would pass the tests without being right.
