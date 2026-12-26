# blank

An empty integration, without a route or a component. It builds and starts as it is, and
does nothing until a route is written in it.

## Files

| file | what it holds |
|---|---|
| `pom.xml` | the Maven project: Camel Quarkus, the YAML DSL, metrics, traces and JSON logs |
| `src/main/resources/application.properties` | configuration, every value overridable per environment |

## Write a route

Create `src/main/resources/routes/<name>.camel.yaml`, one file per route. Every file of that
folder is loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

Each component a route uses needs its dependency in `pom.xml`. The Web IDE adds it from the
routes. In another editor, add it yourself, without a version. For a route that starts from
`timer`:

```xml
<dependency>
  <groupId>org.apache.camel.quarkus</groupId>
  <artifactId>camel-quarkus-timer</artifactId>
</dependency>
```

Build with `mvn package`, run with `java -jar target/quarkus-app/quarkus-run.jar`.
