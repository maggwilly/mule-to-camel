# How to use Salesforce Change Data Capture to Kafka

[Home](Home) · How to use · [Enterprise use cases](Enterprise-use-cases)

Every RMIA template is used the same way. A repository is created from it, adapted, then deployed as an integration whose settings — properties, secrets, storage, replicas — are given per environment. Only the values differ, listed below.

## Create the project

1. In **Integration Fabric**, go to **Integrations**, create a repository and choose **Create routes from template**.
2. In **Template Selection**, search for *Salesforce Change Data Capture to Kafka*, or filter on the **RMIA** source, and select it. **What's included** lists what it brings.
3. In **Repo Configuration**, name the repository after what it will do in your company — `salesforce-account-events`, not `salesforce-cdc-to-kafka` — then create. The Web IDE opens on it.
4. Adapt the routes to your systems if needed. The files and their roles are listed on the [Home](Home) page. Commit.

The repository is a copy, so later changes to the template do not reach it.

## Before the first deployment

- **Secrets** — a stored configuration in Secret Manager holding `SF_CLIENT_ID`, `SF_CLIENT_SECRET`, available in the environment.
- **Storage** — a volume for `salesforce.position-dir`, persistent.
- **Salesforce** — Change Data Capture enabled on the objects (Setup, Change Data Capture); a connected app with the client credentials flow and a run-as user allowed to read them; outbound access to `api.pubsub.salesforce.com:7443`.
- **Kafka topics** — one per object, `<kafka.topic-prefix>.<Object>`, and `kafka.error-topic`.
- **Network** — the systems the integration calls reachable from the environment, through a private link for a system inside the company network.

## Deploy it

1. In **Runtime Manager**, go to **Integrations**, choose **Create Integration**, set **Source mode** to **Git** and choose the repository, then a branch in development or a release in test and production.
2. Turn **Expose HTTP Endpoint** off — this integration answers no HTTP call except its health checks — then create.
3. Choose **Bind to environment**.
4. Under **Add Capability**, **Configuration**, add a property file holding the values of the table below for this environment.
5. Under **Add Capability**, **Environment**, add one line per secret, read from the stored configuration — `SF_CLIENT_ID=secret:<configuration>/<key>`, `SF_CLIENT_SECRET=secret:<configuration>/<key>`.
6. Under **Add Capability**, **Volumes**, mount the volume at `salesforce.position-dir`.
7. In **Overview**, open the **Scaling** tab and set the replicas — one, because two subscriptions would publish every change twice.
8. Choose **Apply changes**. The environment builds the image from the repository and starts the integration.

A property changed later is applied when the integration restarts; with **Hot Reload** on, a change of the property file restarts it.

## The container image

The project builds its own image with Jib, through the Quarkus extension `quarkus-container-image-jib` declared in its `pom.xml`, so there is no Dockerfile. The image runs Java 21 because the base image is named in the `pom.xml`, `quarkus.jib.base-jvm-image = registry.access.redhat.com/ubi9/openjdk-21-runtime:1.24`. Quarkus would otherwise choose it from the version of the compiled classes. The routes are YAML, so there are none, and it would take Java 17.

```bash
# image in the local Docker engine
mvn package -Dquarkus.container-image.build=true
# image pushed straight to a registry, no Docker engine needed
mvn package -Dquarkus.container-image.build=true -Dquarkus.container-image.push=true \
  -Dquarkus.container-image.image=<registry>/<group>/salesforce-cdc-to-kafka:<tag>
```

Without `quarkus.container-image.build=true`, `mvn package` builds the application only. The image settings `quarkus.jib.base-jvm-image`, `quarkus.jib.jvm-additional-arguments` (added to the JVM options Quarkus sets, which `quarkus.jib.jvm-arguments` would replace) and `quarkus.jib.ports` go in `application.properties` or as `-D` options. Dependencies, Quarkus and the application are separate layers, so a change of a route or a mapping replaces only the small application layer.

## Properties

The values in `application.properties` are defaults for running the project locally. In an environment, each is overridden by the property file of the integration, so write there only what differs.

| property | default | definition | explanation | how to change it |
|---|---|---|---|---|
| `camel.component.salesforce.login-url` | `https://mycompany.my.salesforce.com` | Address the integration logs in at. | The My Domain URL of the org (`https://<domain>.my.salesforce.com`), which the client credentials flow requires; for a sandbox, its own My Domain URL. | Property file of the integration, one per environment |
| `camel.component.salesforce.client-id` | `${SF_CLIENT_ID:}` | Consumer key of the connected app. | Read from the environment, never written in the file. | Stored configuration in Secret Manager, given to the integration as the environment variable `SF_CLIENT_ID` |
| `camel.component.salesforce.client-secret` | `${SF_CLIENT_SECRET:}` | Consumer secret of the connected app. | Read from the environment, never written in the file. | Stored configuration in Secret Manager, given to the integration as the environment variable `SF_CLIENT_SECRET` |
| `camel.component.salesforce.api-version` | `62.0` | Salesforce API version used. | Change it when the org and the Camel component both support a newer one. | Property file of the integration; the default suits most cases |
| `salesforce.subscribe` | `true` | Starts the subscription. | `false` starts the integration without subscribing, to check its configuration. | Property file of the integration, one per environment |
| `salesforce.channel` | `/data/ChangeEvents` | Channel subscribed to. | `/data/ChangeEvents` for every object enabled for CDC, `/data/AccountChangeEvent` for one object, or a custom channel such as `/data/Integration__chn`. | Property file of the integration, one per environment |
| `salesforce.batch-size` | `100` | Events asked for at a time from the Pub/Sub API. | — | Property file of the integration; the default suits most cases |
| `salesforce.position-dir` | `/deployments/data/salesforce` | Directory of the file where the replay position is kept. | On a persistent volume. Without it, each restart starts from the latest event and misses what happened while it was stopped. | Property file of the integration, one per environment |
| `kafka.brokers` | `localhost:9092` | Kafka bootstrap servers. | Comma-separated `host:port`. A secured cluster also needs `camel.component.kafka.security-protocol`, `sasl-mechanism` and `sasl-jaas-config` in the same property file, the JAAS configuration from a stored configuration. | Property file of the integration, one per environment |
| `kafka.topic-prefix` | `salesforce` | First part of the topic names. | Topics are `<prefix>.<Object>`, such as `salesforce.Account`; create them before the first deployment. | Property file of the integration, one per environment |
| `kafka.error-topic` | `salesforce.changes.unreadable` | Topic of the events that could not be read. | — | Property file of the integration, one per environment |
| `kafka.max-block-ms` | `60000` | Milliseconds a publication waits for Kafka metadata. | With the two below, how long one attempt lasts before it is retried. | Property file of the integration; the default suits most cases |
| `kafka.request-timeout-ms` | `30000` | Milliseconds a request waits for the broker. | — | Property file of the integration; the default suits most cases |
| `kafka.delivery-timeout-ms` | `120000` | Milliseconds a record may take to be delivered, retries included. | — | Property file of the integration; the default suits most cases |
| `kafka.redelivery-delay` | `1000` | Milliseconds before the first retry while Kafka is down, doubled each time. | Kafka failures are retried without end while the subscription waits. | Property file of the integration; the default suits most cases |
| `kafka.max-redelivery-delay` | `60000` | Longest wait between two attempts while Kafka is down. | — | Property file of the integration; the default suits most cases |

### Properties of the project

Kept as they are; listed so that their role is known.

| property | value | definition | explanation |
|---|---|---|---|
| `camel.main.routes-include-pattern` | `classpath:routes/*.camel.yaml` | Files Camel loads as routes. | Every `routes/*.camel.yaml` file is loaded; a route written elsewhere is ignored. |
| `quarkus.otel.metrics.enabled` | `true` | Exports the metrics through OpenTelemetry. | Monitoring reads the route and JVM metrics from there. |
| `quarkus.kafka.devservices.enabled` | `false` | Stops Quarkus from starting a Kafka container of its own in dev mode. | The integration always uses the brokers it is given. |
| `camel.component.properties.location` | `file:/deployments/data/salesforce/replay.properties` | Extra property file Camel reads at start-up. | The file where the integration writes its replay position; keep it on the same volume as `salesforce.position-dir`. |
| `camel.component.properties.ignore-missing-location` | `true` | Starts even when that file does not exist yet. | At the first start there is no position, so the subscription starts from the latest event. |
| `camel.component.salesforce.authentication-type` | `CLIENT_CREDENTIALS` | OAuth flow used to log in to Salesforce. | `CLIENT_CREDENTIALS`: a connected app with the client credentials flow enabled and a run-as user. `JWT` needs a keystore instead of a secret. |

## Changing more than a value

- **A system, a path, a mapping** — change the route or the mapping file in the repository, commit, and apply a new build, because a property changes a value and leaves the flow as it is.
- **A property of your own** — add it to `application.properties` with a default, read it as `{{name}}` in a route, and set it per environment like the others.
- **A Camel component option** — any `camel.component.<component>.<option>` written in the property file configures that component, without changing the routes.
- **The error handling** — in the `configuration-*.camel.yaml` files, which set the exceptions retried, their number and delay, and where a message goes after them.
