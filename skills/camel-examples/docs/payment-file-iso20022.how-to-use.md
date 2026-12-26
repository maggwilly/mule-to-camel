# How to use SEPA Payment File (ISO 20022 pain.001)

[Home](Home) · How to use · [Enterprise use cases](Enterprise-use-cases)

Every RMIA template is used the same way. A repository is created from it, adapted, then deployed as an integration whose settings — properties, secrets, storage, replicas — are given per environment. Only the values differ, listed below.

## Create the project

1. In **Integration Fabric**, go to **Integrations**, create a repository and choose **Create routes from template**.
2. In **Template Selection**, search for *SEPA Payment File (ISO 20022 pain.001)*, or filter on the **RMIA** source, and select it. **What's included** lists what it brings.
3. In **Repo Configuration**, name the repository after what it will do in your company — `supplier-payment-files`, not `payment-file-iso20022` — then create. The Web IDE opens on it.
4. Adapt the routes to your systems if needed. The files and their roles are listed on the [Home](Home) page. Commit.

The repository is a copy, so later changes to the template do not reach it.

## Before the first deployment

- **Secrets** — a stored configuration in Secret Manager holding `BANK_SFTP_PASSWORD`, available in the environment.
- **Kafka topics** — the topics named by `kafka.topic.approved`, `kafka.topic.rejected`, `kafka.topic.rejected-batches`, `kafka.topic.undelivered`, created on the cluster.
- **File** — `known_hosts` of the bank server at `bank.known-hosts-file`, as a stored configuration mounted in the integration.
- **Bank** — the SFTP account, the directory and the host key from the bank, and its test platform for the first files.
- **Network** — the systems the integration calls reachable from the environment, through a private link for a system inside the company network.

## Deploy it

1. In **Runtime Manager**, go to **Integrations**, choose **Create Integration**, set **Source mode** to **Git** and choose the repository, then a branch in development or a release in test and production.
2. Turn **Expose HTTP Endpoint** off — this integration answers no HTTP call except its health checks — then create.
3. Choose **Bind to environment**.
4. Under **Add Capability**, **Configuration**, add a property file holding the values of the table below for this environment.
5. Under **Add Capability**, **Environment**, add one line per secret, read from the stored configuration — `BANK_SFTP_PASSWORD=secret:<configuration>/<key>`.
6. Under **Add Capability**, **Volumes**, mount the stored configuration that holds `known_hosts` of the bank server at `bank.known-hosts-file`.
7. In **Overview**, open the **Scaling** tab and set the replicas — one, because two would write two files for the same execution date.
8. Choose **Apply changes**. The environment builds the image from the repository and starts the integration.

A property changed later is applied when the integration restarts; with **Hot Reload** on, a change of the property file restarts it.

## The container image

The project builds its own image with Jib, through the Quarkus extension `quarkus-container-image-jib` declared in its `pom.xml`, so there is no Dockerfile. The image runs Java 21 because the base image is named in the `pom.xml`, `quarkus.jib.base-jvm-image = registry.access.redhat.com/ubi9/openjdk-21-runtime:1.24`. Quarkus would otherwise choose it from the version of the compiled classes. The routes are YAML, so there are none, and it would take Java 17.

```bash
# image in the local Docker engine
mvn package -Dquarkus.container-image.build=true
# image pushed straight to a registry, no Docker engine needed
mvn package -Dquarkus.container-image.build=true -Dquarkus.container-image.push=true \
  -Dquarkus.container-image.image=<registry>/<group>/payment-file-iso20022:<tag>
```

Without `quarkus.container-image.build=true`, `mvn package` builds the application only. The image settings `quarkus.jib.base-jvm-image`, `quarkus.jib.jvm-additional-arguments` (added to the JVM options Quarkus sets, which `quarkus.jib.jvm-arguments` would replace) and `quarkus.jib.ports` go in `application.properties` or as `-D` options. Dependencies, Quarkus and the application are separate layers, so a change of a route or a mapping replaces only the small application layer.

## Properties

The values in `application.properties` are defaults for running the project locally. In an environment, each is overridden by the property file of the integration, so write there only what differs.

| property | default | definition | explanation | how to change it |
|---|---|---|---|---|
| `kafka.brokers` | `localhost:9092` | Kafka bootstrap servers. | Comma-separated `host:port`. A secured cluster also needs `camel.component.kafka.security-protocol`, `sasl-mechanism` and `sasl-jaas-config` in the same property file, the JAAS configuration from a stored configuration. | Property file of the integration, one per environment |
| `kafka.group-id` | `payment-file-iso20022` | Consumer group of the approved payments. | Keep it across deployments, since a new group reads the topic from the start and pays again what it finds. | Property file of the integration, one per environment |
| `kafka.topic.approved` | `payments.approved` | Topic of the approved payments. | — | Property file of the integration, one per environment |
| `kafka.topic.rejected` | `payments.rejected` | Topic of the payments refused by the checks. | A payment there is a supplier not paid, so watch this topic. | Property file of the integration, one per environment |
| `kafka.topic.rejected-batches` | `payments.batches.rejected` | Topic of the batches whose file the schema refused. | — | Property file of the integration, one per environment |
| `kafka.topic.undelivered` | `payments.files.undelivered` | Topic of the complete files the bank could not receive. | The pain.001 XML, its file name in `x-file-name`, ready to be put on the server again. | Property file of the integration, one per environment |
| `batch.max-payments` | `500` | Payments after which a file is written before the end of its window. | Within the bank limit per file. | Property file of the integration; the default suits most cases |
| `batch.window-ms` | `300000` | Milliseconds a batch gathers payments of one execution date. | Held in memory, so a restart within the window loses the batch. | Property file of the integration; the default suits most cases |
| `debtor.name` | `Firefly Industries SA` | Name of the account holder paying. | At most 140 characters, the schema limit. | Property file of the integration, one per environment |
| `debtor.iban` | `FR7610107001011234567890129` | IBAN the transfers are paid from. | — | Property file of the integration, one per environment |
| `debtor.bic` | `BREDFRPPXXX` | BIC of the debtor bank. | 8 or 11 characters. | Property file of the integration, one per environment |
| `bank.host` | `sftp.bank.example` | SFTP server of the bank. | — | Property file of the integration, one per environment |
| `bank.port` | `22` | Port of the bank server. | — | Property file of the integration, one per environment |
| `bank.directory` | `upload` | Directory the files are put in. | Given by the bank. | Property file of the integration, one per environment |
| `bank.username` | `firefly` | User on the bank server. | — | Property file of the integration, one per environment |
| `bank.password` | `${BANK_SFTP_PASSWORD:}` | Password on the bank server. | Many banks require a key instead. In that case, set `privateKeyFile` on the endpoint and mount the key from a stored configuration. | Stored configuration in Secret Manager, given to the integration as the environment variable `BANK_SFTP_PASSWORD` |
| `bank.known-hosts-file` | `/deployments/ssh/known_hosts` | Key of the bank server. | Mount it from a stored configuration; the bank gives its key fingerprint. | Property file of the integration, one per environment |
| `bank.connect-timeout` | `10000` | Milliseconds to open the SFTP connection. | — | Property file of the integration; the default suits most cases |
| `bank.max-redeliveries` | `3` | Retries of a delivery that failed. | After them, the file goes to the undelivered topic. | Property file of the integration; the default suits most cases |
| `bank.redelivery-delay` | `5000` | Milliseconds before the first retry, doubled each time. | — | Property file of the integration; the default suits most cases |

### Properties of the project

Kept as they are; listed so that their role is known.

| property | value | definition | explanation |
|---|---|---|---|
| `camel.main.routes-include-pattern` | `classpath:routes/*.camel.yaml` | Files Camel loads as routes. | Every `routes/*.camel.yaml` file is loaded; a route written elsewhere is ignored. |
| `quarkus.otel.metrics.enabled` | `true` | Exports the metrics through OpenTelemetry. | Monitoring reads the route and JVM metrics from there. |
| `quarkus.kafka.devservices.enabled` | `false` | Stops Quarkus from starting a Kafka container of its own in dev mode. | The integration always uses the brokers it is given. |
| `bank.strict-host-key-checking` | `yes` | Refuses a server whose key is not in `known_hosts`. | Keep `yes`, because a payment file must never reach another server. |

## Changing more than a value

- **A system, a path, a mapping** — change the route or the mapping file in the repository, commit, and apply a new build, because a property changes a value and leaves the flow as it is.
- **A property of your own** — add it to `application.properties` with a default, read it as `{{name}}` in a route, and set it per environment like the others.
- **A Camel component option** — any `camel.component.<component>.<option>` written in the property file configures that component, without changing the routes.
- **The error handling** — in the `configuration-*.camel.yaml` files, which set the exceptions retried, their number and delay, and where a message goes after them.
