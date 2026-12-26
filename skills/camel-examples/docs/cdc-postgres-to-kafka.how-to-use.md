# How to use PostgreSQL Change Data Capture to Kafka

[Home](Home) · How to use · [Enterprise use cases](Enterprise-use-cases)

Every RMIA template is used the same way. A repository is created from it, adapted, then deployed as an integration whose settings — properties, secrets, storage, replicas — are given per environment. Only the values differ, listed below.

## Create the project

1. In **Integration Fabric**, go to **Integrations**, create a repository and choose **Create routes from template**.
2. In **Template Selection**, search for *PostgreSQL Change Data Capture to Kafka*, or filter on the **RMIA** source, and select it. **What's included** lists what it brings.
3. In **Repo Configuration**, name the repository after what it will do in your company — `erp-orders-cdc`, not `cdc-postgres-to-kafka` — then create. The Web IDE opens on it.
4. Adapt the routes to your systems if needed. The files and their roles are listed on the [Home](Home) page. Commit.

The repository is a copy, so later changes to the template do not reach it.

## Before the first deployment

- **Secrets** — a stored configuration in Secret Manager holding `CDC_DB_PASSWORD`, available in the environment.
- **Storage** — a volume for the directory of `cdc.offset-file`, persistent.
- **Database** — the source database prepared for logical replication (see the Home page).
- **Network** — the systems the integration calls reachable from the environment, through a private link for a system inside the company network.

## Deploy it

1. In **Runtime Manager**, go to **Integrations**, choose **Create Integration**, set **Source mode** to **Git** and choose the repository, then a branch in development or a release in test and production.
2. Turn **Expose HTTP Endpoint** off — this integration answers no HTTP call except its health checks — then create.
3. Choose **Bind to environment**.
4. Under **Add Capability**, **Configuration**, add a property file holding the values of the table below for this environment.
5. Under **Add Capability**, **Environment**, add one line per secret, read from the stored configuration — `CDC_DB_PASSWORD=secret:<configuration>/<key>`.
6. Under **Add Capability**, **Volumes**, mount the volume at the directory of `cdc.offset-file`.
7. In **Overview**, open the **Scaling** tab and set the replicas — one, because two engines would compete for the slot.
8. Choose **Apply changes**. The environment builds the image from the repository and starts the integration.

A property changed later is applied when the integration restarts; with **Hot Reload** on, a change of the property file restarts it.

## The container image

The project builds its own image with Jib, through the Quarkus extension `quarkus-container-image-jib` declared in its `pom.xml`, so there is no Dockerfile. The image runs Java 21 because the base image is named in the `pom.xml`, `quarkus.jib.base-jvm-image = registry.access.redhat.com/ubi9/openjdk-21-runtime:1.24`. Quarkus would otherwise choose it from the version of the compiled classes. The routes are YAML, so there are none, and it would take Java 17.

```bash
# image in the local Docker engine
mvn package -Dquarkus.container-image.build=true
# image pushed straight to a registry, no Docker engine needed
mvn package -Dquarkus.container-image.build=true -Dquarkus.container-image.push=true \
  -Dquarkus.container-image.image=<registry>/<group>/cdc-postgres-to-kafka:<tag>
```

Without `quarkus.container-image.build=true`, `mvn package` builds the application only. The image settings `quarkus.jib.base-jvm-image`, `quarkus.jib.jvm-additional-arguments` (added to the JVM options Quarkus sets, which `quarkus.jib.jvm-arguments` would replace) and `quarkus.jib.ports` go in `application.properties` or as `-D` options. Dependencies, Quarkus and the application are separate layers, so a change of a route or a mapping replaces only the small application layer.

## Properties

The values in `application.properties` are defaults for running the project locally. In an environment, each is overridden by the property file of the integration, so write there only what differs.

| property | default | definition | explanation | how to change it |
|---|---|---|---|---|
| `cdc.name` | `shop` | Name of the Debezium engine. | Shown in its logs and metrics. | Property file of the integration, one per environment |
| `cdc.database.host` | `localhost` | Host of the source database. | — | Property file of the integration, one per environment |
| `cdc.database.port` | `5432` | Port of the source database. | — | Property file of the integration, one per environment |
| `cdc.database.name` | `shop` | Source database. | — | Property file of the integration, one per environment |
| `cdc.database.user` | `cdc` | Replication user. | A role with `replication` and `select` on the tables captured. | Property file of the integration, one per environment |
| `cdc.database.password` | `${CDC_DB_PASSWORD:}` | Password of the replication user. | Read from the environment, never written in the file. | Stored configuration in Secret Manager, given to the integration as the environment variable `CDC_DB_PASSWORD` |
| `cdc.topic-prefix` | `shop` | First part of the topic names. | Topics are `<prefix>.<schema>.<table>`; create them before the first deployment. | Property file of the integration, one per environment |
| `cdc.tables` | `public.customers,public.orders` | Tables captured, as `schema.table`, comma-separated. | A table added later is captured from that moment on, without its existing rows. | Property file of the integration, one per environment |
| `cdc.slot` | `camel_cdc` | Logical replication slot. | One slot per integration, because two integrations on the same slot compete for its changes. | Property file of the integration, one per environment |
| `cdc.publication` | `camel_cdc` | PostgreSQL publication. | Created by Debezium for the tables listed, or beforehand by a DBA. | Property file of the integration, one per environment |
| `cdc.snapshot-mode` | `initial` | What happens at the first start. | `initial` publishes the existing rows first, as `snapshot`; `never` starts from the changes made from then on. | Property file of the integration; the default suits most cases |
| `cdc.offset-file` | `/deployments/data/cdc-offsets.dat` | Where the position in the log is kept. | On a persistent volume. Without it, each restart takes a new snapshot. | Property file of the integration, one per environment |
| `cdc.max-redeliveries` | `3` | Retries of a change that cannot be turned into an event. | After them, the change goes to `kafka.error-topic`. Kafka failures are retried without end. | Property file of the integration; the default suits most cases |
| `cdc.redelivery-delay` | `1000` | Milliseconds before the first retry, doubled each time. | — | Property file of the integration; the default suits most cases |
| `cdc.max-redelivery-delay` | `60000` | Longest delay between two retries. | Also the longest wait between two attempts while Kafka is down. | Property file of the integration; the default suits most cases |
| `kafka.brokers` | `localhost:9092` | Kafka bootstrap servers. | Comma-separated `host:port`. A secured cluster also needs `camel.component.kafka.security-protocol`, `sasl-mechanism` and `sasl-jaas-config` in the same property file, the JAAS configuration from a stored configuration. | Property file of the integration, one per environment |
| `kafka.error-topic` | `shop.changes.errors` | Topic of the changes that could not be converted. | — | Property file of the integration, one per environment |
| `kafka.max-block-ms` | `60000` | Milliseconds a publication waits for Kafka metadata. | With the two below, how long one attempt lasts before it is retried. | Property file of the integration; the default suits most cases |
| `kafka.request-timeout-ms` | `30000` | Milliseconds a request waits for the broker. | — | Property file of the integration; the default suits most cases |
| `kafka.delivery-timeout-ms` | `120000` | Milliseconds a record may take to be delivered, retries included. | At least `request-timeout-ms` plus the linger time. | Property file of the integration; the default suits most cases |

### Properties of the project

Kept as they are; listed so that their role is known.

| property | value | definition | explanation |
|---|---|---|---|
| `camel.main.routes-include-pattern` | `classpath:routes/*.camel.yaml` | Files Camel loads as routes. | Every `routes/*.camel.yaml` file is loaded; a route written elsewhere is ignored. |
| `quarkus.kafka.devservices.enabled` | `false` | Stops Quarkus from starting a Kafka container of its own in dev mode. | The integration always uses the brokers it is given. |
| `quarkus.otel.metrics.enabled` | `true` | Exports the metrics through OpenTelemetry. | Monitoring reads the route and JVM metrics from there. |

## Changing more than a value

- **A system, a path, a mapping** — change the route or the mapping file in the repository, commit, and apply a new build, because a property changes a value and leaves the flow as it is.
- **A property of your own** — add it to `application.properties` with a default, read it as `{{name}}` in a route, and set it per environment like the others.
- **A Camel component option** — any `camel.component.<component>.<option>` written in the property file configures that component, without changing the routes.
- **The error handling** — in the `configuration-*.camel.yaml` files, which set the exceptions retried, their number and delay, and where a message goes after them.
