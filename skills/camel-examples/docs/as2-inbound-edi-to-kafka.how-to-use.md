# How to use AS2 Inbound EDI Messages to Kafka

[Home](Home) · How to use · [Enterprise use cases](Enterprise-use-cases)

Every RMIA template is used the same way. A repository is created from it, adapted, then deployed as an integration whose settings — properties, secrets, storage, replicas — are given per environment. Only the values differ, listed below.

## Create the project

1. In **Integration Fabric**, go to **Integrations**, create a repository and choose **Create routes from template**.
2. In **Template Selection**, search for *AS2 Inbound EDI Messages to Kafka*, or filter on the **RMIA** source, and select it. **What's included** lists what it brings.
3. In **Repo Configuration**, name the repository after what it will do in your company — `partner-edi-inbound`, not `as2-inbound-edi-to-kafka` — then create. The Web IDE opens on it.
4. Adapt the routes to your systems if needed. The files and their roles are listed on the [Home](Home) page. Commit.

The repository is a copy, so later changes to the template do not reach it.

## Before the first deployment

- **Secrets** — a stored configuration in Secret Manager holding `AS2_KEYSTORE_PASSWORD`, available in the environment.
- **File** — the AS2 keystore at `as2.keystore`, as a stored configuration mounted in the integration.
- **Partner** — the partnership agreed, which means our AS2 id and URL given to the partner, its AS2 id, its certificate imported in the keystore and ours sent to it.
- **Exposure** — the AS2 server listens on `as2.server-port`, apart from the runtime port 8080. The partners must reach that port, which is a point to settle when the integration is exposed.
- **Kafka topics** — one per message type, `<kafka.topic-prefix>.<type>`, and the unrouted and unreadable topics.
- **Network** — the systems the integration calls reachable from the environment, through a private link for a system inside the company network.

## Deploy it

1. In **Runtime Manager**, go to **Integrations**, choose **Create Integration**, set **Source mode** to **Git** and choose the repository, then a branch in development or a release in test and production.
2. Turn **Expose HTTP Endpoint** off — this integration answers no HTTP call except its health checks — then create.
3. Choose **Bind to environment**.
4. Under **Add Capability**, **Configuration**, add a property file holding the values of the table below for this environment.
5. Under **Add Capability**, **Environment**, add one line per secret, read from the stored configuration — `AS2_KEYSTORE_PASSWORD=secret:<configuration>/<key>`.
6. Under **Add Capability**, **Volumes**, mount the stored configuration that holds the AS2 keystore at `as2.keystore`.
7. In **Overview**, open the **Scaling** tab and set the replicas — one per AS2 URL; with more, a duplicate sent to two replicas at once may be published twice.
8. Choose **Apply changes**. The environment builds the image from the repository and starts the integration.

A property changed later is applied when the integration restarts; with **Hot Reload** on, a change of the property file restarts it.

## The container image

The project builds its own image with Jib, through the Quarkus extension `quarkus-container-image-jib` declared in its `pom.xml`, so there is no Dockerfile. The image runs Java 21 because the base image is named in the `pom.xml`, `quarkus.jib.base-jvm-image = registry.access.redhat.com/ubi9/openjdk-21-runtime:1.24`. Quarkus would otherwise choose it from the version of the compiled classes. The routes are YAML, so there are none, and it would take Java 17.

```bash
# image in the local Docker engine
mvn package -Dquarkus.container-image.build=true
# image pushed straight to a registry, no Docker engine needed
mvn package -Dquarkus.container-image.build=true -Dquarkus.container-image.push=true \
  -Dquarkus.container-image.image=<registry>/<group>/as2-inbound-edi-to-kafka:<tag>
```

Without `quarkus.container-image.build=true`, `mvn package` builds the application only. The image settings `quarkus.jib.base-jvm-image`, `quarkus.jib.jvm-additional-arguments` (added to the JVM options Quarkus sets, which `quarkus.jib.jvm-arguments` would replace) and `quarkus.jib.ports` go in `application.properties` or as `-D` options. Dependencies, Quarkus and the application are separate layers, so a change of a route or a mapping replaces only the small application layer.

## Properties

The values in `application.properties` are defaults for running the project locally. In an environment, each is overridden by the property file of the integration, so write there only what differs.

| property | default | definition | explanation | how to change it |
|---|---|---|---|---|
| `as2.server-port` | `8090` | Port the AS2 server listens on. | A listener of its own, apart from the runtime port 8080. It has to be exposed for the partners to reach it. | Property file of the integration, one per environment |
| `as2.request-uri` | `/as2` | Path the partners post their messages to. | Part of the AS2 URL given to each partner. | Property file of the integration, one per environment |
| `as2.server-fqdn` | `as2.camelx.example` | Host name written in the message ids of the MDNs. | The public name of the AS2 endpoint. | Property file of the integration, one per environment |
| `as2.keystore` | `/deployments/as2/as2.p12` | PKCS12 file holding our AS2 key and the partner certificate. | Mount it from a stored configuration; aliases `as2.key-alias` (our key and certificate) and `as2.partner-alias` (the partner certificate). | Property file of the integration, one per environment |
| `as2.keystore-password` | `${AS2_KEYSTORE_PASSWORD:}` | Password of the keystore and of our key. | Read from the environment, never written in the file. | Stored configuration in Secret Manager, given to the integration as the environment variable `AS2_KEYSTORE_PASSWORD` |
| `as2.key-alias` | `camelx` | Alias of our key and certificate in the keystore. | Our certificate is the one sent to the partner, who checks our signatures and encrypts for us with it. | Property file of the integration, one per environment |
| `as2.partner-alias` | `partnera` | Alias of the partner certificate in the keystore. | Used to check the partner signature, and to encrypt for the partner. | Property file of the integration, one per environment |
| `edi.message-types` | `ORDERS,DESADV,INVOIC,ORDRSP` | EDIFACT message types published, comma-separated. | Each goes to `<prefix>.<type in lower case>`; any other type goes to the unrouted topic, still acknowledged. | Property file of the integration, one per environment |
| `kafka.brokers` | `localhost:9092` | Kafka bootstrap servers. | Comma-separated `host:port`. A secured cluster also needs `camel.component.kafka.security-protocol`, `sasl-mechanism` and `sasl-jaas-config` in the same property file, the JAAS configuration from a stored configuration. | Property file of the integration, one per environment |
| `kafka.topic-prefix` | `edi` | First part of the topic names. | Topics are `<prefix>.orders`, `<prefix>.desadv`…; create them before the first deployment. | Property file of the integration, one per environment |
| `kafka.topic.unrouted` | `edi.unrouted` | Topic of the interchanges of no known type. | — | Property file of the integration, one per environment |
| `kafka.topic.unreadable` | `edi.unreadable` | Topic of what could not be read as EDIFACT. | As received, with `x-rejection-reason`. | Property file of the integration, one per environment |
| `kafka.max-block-ms` | `10000` | Milliseconds a publication waits for Kafka metadata. | Keep the retries within the read timeout of the partner AS2 software. | Property file of the integration; the default suits most cases |
| `kafka.request-timeout-ms` | `10000` | Milliseconds a request waits for the broker. | — | Property file of the integration; the default suits most cases |
| `kafka.delivery-timeout-ms` | `20000` | Milliseconds a record may take to be delivered. | — | Property file of the integration; the default suits most cases |
| `kafka.max-redeliveries` | `2` | Retries of a publication when Kafka is unreachable. | After them, the partner gets HTTP 500 and no MDN, and sends again later. | Property file of the integration; the default suits most cases |
| `kafka.redelivery-delay` | `2000` | Milliseconds between two retries. | — | Property file of the integration; the default suits most cases |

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
