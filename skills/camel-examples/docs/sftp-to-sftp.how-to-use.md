# How to use SFTP to SFTP File Transfer

[Home](Home) · How to use · [Enterprise use cases](Enterprise-use-cases)

Every RMIA template is used the same way. A repository is created from it, adapted, then deployed as an integration whose settings — properties, secrets, storage, replicas — are given per environment. Only the values differ, listed below.

## Create the project

1. In **Integration Fabric**, go to **Integrations**, create a repository and choose **Create routes from template**.
2. In **Template Selection**, search for *SFTP to SFTP File Transfer*, or filter on the **RMIA** source, and select it. **What's included** lists what it brings.
3. In **Repo Configuration**, name the repository after what it will do in your company — `bank-statements-transfer`, not `sftp-to-sftp` — then create. The Web IDE opens on it.
4. Adapt the routes to your systems if needed. The files and their roles are listed on the [Home](Home) page. Commit.

The repository is a copy, so later changes to the template do not reach it.

## Before the first deployment

- **Secrets** — a stored configuration in Secret Manager holding `SOURCE_SFTP_PASSWORD`, `TARGET_SFTP_PASSWORD`, available in the environment.
- **File** — `known_hosts` at `sftp.known-hosts-file`, as a stored configuration mounted in the integration.
- **Network** — the systems the integration calls reachable from the environment, through a private link for a system inside the company network.

## Deploy it

1. In **Runtime Manager**, go to **Integrations**, choose **Create Integration**, set **Source mode** to **Git** and choose the repository, then a branch in development or a release in test and production.
2. Turn **Expose HTTP Endpoint** off — this integration answers no HTTP call except its health checks — then create.
3. Choose **Bind to environment**.
4. Under **Add Capability**, **Configuration**, add a property file holding the values of the table below for this environment.
5. Under **Add Capability**, **Environment**, add one line per secret, read from the stored configuration — `SOURCE_SFTP_PASSWORD=secret:<configuration>/<key>`, `TARGET_SFTP_PASSWORD=secret:<configuration>/<key>`.
6. Under **Add Capability**, **Volumes**, mount the stored configuration that holds `known_hosts` at `sftp.known-hosts-file`.
7. In **Overview**, open the **Scaling** tab and set the replicas — one.
8. Choose **Apply changes**. The environment builds the image from the repository and starts the integration.

A property changed later is applied when the integration restarts; with **Hot Reload** on, a change of the property file restarts it.

## The container image

The project builds its own image with Jib, through the Quarkus extension `quarkus-container-image-jib` declared in its `pom.xml`, so there is no Dockerfile. The image runs Java 21 because the base image is named in the `pom.xml`, `quarkus.jib.base-jvm-image = registry.access.redhat.com/ubi9/openjdk-21-runtime:1.24`. Quarkus would otherwise choose it from the version of the compiled classes. The routes are YAML, so there are none, and it would take Java 17.

```bash
# image in the local Docker engine
mvn package -Dquarkus.container-image.build=true
# image pushed straight to a registry, no Docker engine needed
mvn package -Dquarkus.container-image.build=true -Dquarkus.container-image.push=true \
  -Dquarkus.container-image.image=<registry>/<group>/sftp-to-sftp:<tag>
```

Without `quarkus.container-image.build=true`, `mvn package` builds the application only. The image settings `quarkus.jib.base-jvm-image`, `quarkus.jib.jvm-additional-arguments` (added to the JVM options Quarkus sets, which `quarkus.jib.jvm-arguments` would replace) and `quarkus.jib.ports` go in `application.properties` or as `-D` options. Dependencies, Quarkus and the application are separate layers, so a change of a route or a mapping replaces only the small application layer.

## Properties

The values in `application.properties` are defaults for running the project locally. In an environment, each is overridden by the property file of the integration, so write there only what differs.

| property | default | definition | explanation | how to change it |
|---|---|---|---|---|
| `source.host` | `sftp.partner.example` | SFTP server files are taken from. | — | Property file of the integration, one per environment |
| `source.port` | `22` | Port of the source server. | — | Property file of the integration, one per environment |
| `source.directory` | `inbox` | Directory read on the source server. | Relative to the home directory of the user. | Property file of the integration, one per environment |
| `source.username` | `partner` | User on the source server. | — | Property file of the integration, one per environment |
| `source.password` | `${SOURCE_SFTP_PASSWORD:}` | Password on the source server. | Read from the environment, never written in the file. | Stored configuration in Secret Manager, given to the integration as the environment variable `SOURCE_SFTP_PASSWORD` |
| `source.poll.delay` | `10000` | Milliseconds between two reads of the source directory. | — | Property file of the integration; the default suits most cases |
| `target.host` | `sftp.archive.example` | SFTP server files are written to. | — | Property file of the integration, one per environment |
| `target.port` | `22` | Port of the target server. | — | Property file of the integration, one per environment |
| `target.directory` | `outbox` | Directory written on the target server. | Files are sorted under it by type. | Property file of the integration, one per environment |
| `target.username` | `archive` | User on the target server. | — | Property file of the integration, one per environment |
| `target.password` | `${TARGET_SFTP_PASSWORD:}` | Password on the target server. | Read from the environment, never written in the file. | Stored configuration in Secret Manager, given to the integration as the environment variable `TARGET_SFTP_PASSWORD` |
| `sftp.known-hosts-file` | `/deployments/ssh/known_hosts` | Keys of the two servers. | Mount it from a stored configuration; get the keys with `ssh-keyscan -p <port> <host>`. | Property file of the integration, one per environment |
| `transfer.max-redeliveries` | `3` | Retries of a failed write to the target. | After them, the file is moved to `.failed` on the source. | Property file of the integration; the default suits most cases |
| `transfer.redelivery-delay` | `2000` | Milliseconds before the first retry, doubled each time. | — | Property file of the integration; the default suits most cases |

### Properties of the project

Kept as they are; listed so that their role is known.

| property | value | definition | explanation |
|---|---|---|---|
| `camel.main.routes-include-pattern` | `classpath:routes/*.camel.yaml` | Files Camel loads as routes. | Every `routes/*.camel.yaml` file is loaded; a route written elsewhere is ignored. |
| `sftp.strict-host-key-checking` | `yes` | Refuses a server whose key is not in `known_hosts`. | Keep `yes` outside a test, because `no` accepts any server answering at the address. |
| `quarkus.otel.metrics.enabled` | `true` | Exports the metrics through OpenTelemetry. | Monitoring reads the route and JVM metrics from there. |

## Changing more than a value

- **A system, a path, a mapping** — change the route or the mapping file in the repository, commit, and apply a new build, because a property changes a value and leaves the flow as it is.
- **A property of your own** — add it to `application.properties` with a default, read it as `{{name}}` in a route, and set it per environment like the others.
- **A Camel component option** — any `camel.component.<component>.<option>` written in the property file configures that component, without changing the routes.
- **The error handling** — in the `configuration-*.camel.yaml` files, which set the exceptions retried, their number and delay, and where a message goes after them.
