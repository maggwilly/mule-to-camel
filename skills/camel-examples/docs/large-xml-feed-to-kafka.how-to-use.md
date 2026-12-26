# How to use Large XML Product Feed to Kafka

[Home](Home) · How to use · [Enterprise use cases](Enterprise-use-cases)

Every RMIA template is used the same way. A repository is created from it, adapted, then deployed as an integration whose settings — properties, secrets, storage, replicas — are given per environment. Only the values differ, listed below.

## Create the project

1. In **Integration Fabric**, go to **Integrations**, create a repository and choose **Create routes from template**.
2. In **Template Selection**, search for *Large XML Product Feed to Kafka*, or filter on the **RMIA** source, and select it. **What's included** lists what it brings.
3. In **Repo Configuration**, name the repository after what it will do in your company — `supplier-catalogues`, not `large-xml-feed-to-kafka` — then create. The Web IDE opens on it.
4. Adapt the routes to your systems if needed. The files and their roles are listed on the [Home](Home) page. Commit.

The repository is a copy, so later changes to the template do not reach it.

## Before the first deployment

- **Kafka topics** — the topics named by `kafka.topic`, `kafka.error-topic`, created on the cluster.
- **Storage** — a volume for `feed.input.dir`, where the catalogues are dropped.
- **Network** — the systems the integration calls reachable from the environment, through a private link for a system inside the company network.

## Deploy it

1. In **Runtime Manager**, go to **Integrations**, choose **Create Integration**, set **Source mode** to **Git** and choose the repository, then a branch in development or a release in test and production.
2. Turn **Expose HTTP Endpoint** off — this integration answers no HTTP call except its health checks — then create.
3. Choose **Bind to environment**.
4. Under **Add Capability**, **Configuration**, add a property file holding the values of the table below for this environment.
5. Under **Add Capability**, **Volumes**, mount the volume at `feed.input.dir`.
6. In **Overview**, open the **Scaling** tab and set the replicas — one, because the directory is read by one instance.
7. Choose **Apply changes**. The environment builds the image from the repository and starts the integration.

A property changed later is applied when the integration restarts; with **Hot Reload** on, a change of the property file restarts it.

## The container image

The project builds its own image with Jib, through the Quarkus extension `quarkus-container-image-jib` declared in its `pom.xml`, so there is no Dockerfile. The image runs Java 21 because the base image is named in the `pom.xml`, `quarkus.jib.base-jvm-image = registry.access.redhat.com/ubi9/openjdk-21-runtime:1.24`. Quarkus would otherwise choose it from the version of the compiled classes. The routes are YAML, so there are none, and it would take Java 17.

```bash
# image in the local Docker engine
mvn package -Dquarkus.container-image.build=true
# image pushed straight to a registry, no Docker engine needed
mvn package -Dquarkus.container-image.build=true -Dquarkus.container-image.push=true \
  -Dquarkus.container-image.image=<registry>/<group>/large-xml-feed-to-kafka:<tag>
```

Without `quarkus.container-image.build=true`, `mvn package` builds the application only. The image settings `quarkus.jib.base-jvm-image`, `quarkus.jib.jvm-additional-arguments` (added to the JVM options Quarkus sets, which `quarkus.jib.jvm-arguments` would replace) and `quarkus.jib.ports` go in `application.properties` or as `-D` options. Dependencies, Quarkus and the application are separate layers, so a change of a route or a mapping replaces only the small application layer.

## Properties

The values in `application.properties` are defaults for running the project locally. In an environment, each is overridden by the property file of the integration, so write there only what differs.

| property | default | definition | explanation | how to change it |
|---|---|---|---|---|
| `feed.input.dir` | `/deployments/data/feeds` | Directory the catalogues are read from. | Mount a volume there; files done move to `.done/<date>/`, files stopped to `.failed/`. | Property file of the integration, one per environment |
| `feed.poll-delay` | `10000` | Milliseconds between two reads of the directory. | — | Property file of the integration; the default suits most cases |
| `feed.read-lock-min-age` | `30s` | How long a file must stay unchanged before it is read. | Longer than the pauses of the slowest upload, so that a file is never read while it is still written. | Property file of the integration; the default suits most cases |
| `kafka.brokers` | `localhost:9092` | Kafka bootstrap servers. | Comma-separated `host:port`. A secured cluster also needs `camel.component.kafka.security-protocol`, `sasl-mechanism` and `sasl-jaas-config` in the same property file, the JAAS configuration from a stored configuration. | Property file of the integration, one per environment |
| `kafka.topic` | `catalog.products` | Topic of the product events. | Keyed by `SUPPLIER_PID`; a compacted topic keeps the last version of each product. | Property file of the integration, one per environment |
| `kafka.error-topic` | `catalog.products.rejected` | Topic of the products that could not be read or mapped. | The product XML, with its file, position and reason in headers. | Property file of the integration, one per environment |
| `kafka.linger-ms` | `0` | Milliseconds the producer waits to batch a record with others. | Keep 0, because products are sent one by one and each waits for its acknowledgement; 5, the default of the Kafka 4 client, made the feed four times slower. | Property file of the integration; the default suits most cases |
| `kafka.max-block-ms` | `30000` | Milliseconds a publication waits for Kafka metadata. | — | Property file of the integration; the default suits most cases |
| `kafka.request-timeout-ms` | `15000` | Milliseconds a request waits for the broker. | — | Property file of the integration; the default suits most cases |
| `kafka.delivery-timeout-ms` | `60000` | Milliseconds a record may take to be delivered, retries included. | — | Property file of the integration; the default suits most cases |
| `kafka.max-redeliveries` | `5` | Retries of a publication when Kafka is unreachable. | After them, the file stops and moves to `.failed/`. | Property file of the integration; the default suits most cases |
| `kafka.redelivery-delay` | `2000` | Milliseconds before the first retry, doubled each time. | — | Property file of the integration; the default suits most cases |

### Properties of the project

Kept as they are; listed so that their role is known.

| property | value | definition | explanation |
|---|---|---|---|
| `camel.main.routes-include-pattern` | `classpath:routes/*.camel.yaml` | Files Camel loads as routes. | Every `routes/*.camel.yaml` file is loaded; a route written elsewhere is ignored. |
| `quarkus.otel.metrics.enabled` | `true` | Exports the metrics through OpenTelemetry. | Monitoring reads the route and JVM metrics from there. |
| `quarkus.kafka.devservices.enabled` | `false` | Stops Quarkus from starting a Kafka container of its own in dev mode. | The integration always uses the brokers it is given. |

## Changing more than a value

- **A system, a path, a mapping** — change the route or the mapping file in the repository, commit, and apply a new build, because a property changes a value and leaves the flow as it is.
- **A property of your own** — add it to `application.properties` with a default, read it as `{{name}}` in a route, and set it per environment like the others.
- **A Camel component option** — any `camel.component.<component>.<option>` written in the property file configures that component, without changing the routes.
- **The error handling** — in the `configuration-*.camel.yaml` files, which set the exceptions retried, their number and delay, and where a message goes after them.
