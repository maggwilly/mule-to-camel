---
name: camel-dependency-map
description: Maps each connector, module and component of a Mule 4 application to its Apache Camel Quarkus equivalent, checked against the official catalogue, or to a workaround. Use to find the Camel equivalent of a Mule connector or to list the dependencies of a migration.
---
# Dependencies

```bash
python "${CLAUDE_SKILL_DIR}/scripts/map_dependencies.py" work/<app>
```

It relies on two files shared by all projects, at the plugin root:

- `catalog/camel-quarkus.json`: extract of the official catalogue. Refresh it with `refresh_catalog.py --version <x>`, which then checks that all our targets exist and are not deprecated.
- `catalog/mule-to-camel.yaml`: our mappings.

**Never name a component from memory**: if it is not in `camel-quarkus.json`, it does not exist for this bench.

| Type | Meaning |
|---|---|
| `direct` | same role, copy the settings |
| `adapt` | equivalent, but some behaviour differs: read `note` |
| `workaround` | no equivalent. Usual ones (gateway policies, encrypted properties) are accepted automatically; any other makes the project non-standard |

## Choosing a workaround

Look in this order and stop at the first that works:

1. another component of the catalogue, or two chained together;
2. an EIP, a data format or an expression language;
3. the service's protocol through a generic component (`http`, `jms`, `cxf`, `sql`);
4. a small Java bean, as the last resort, under the rules of `${CLAUDE_PLUGIN_ROOT}/skills/camel-project/references/java-beans.md`.

Present to the person the real need (what does the application do with this module?), at most two solutions, and what each one changes in operation. Record the choice in `analysis/dependencies.decisions.yaml`:

```yaml
"os:store": {camel: [sql], reason: "values shared by two instances, database already available"}
```

For a module with no mapping, add it to the catalogue with the **capitalize** skill, not to the project's decisions. The next project will benefit.
