# How to use HR Joiners, Movers and Leavers to LDAP

[Home](Home) · How to use · [Enterprise use cases](Enterprise-use-cases)

Every RMIA template is used the same way. A repository is created from it, adapted, then deployed as an integration whose settings — properties, secrets, storage, replicas — are given per environment. Only the values differ, listed below.

## Create the project

1. In **Integration Fabric**, go to **Integrations**, create a repository and choose **Create routes from template**.
2. In **Template Selection**, search for *HR Joiners, Movers and Leavers to LDAP*, or filter on the **RMIA** source, and select it. **What's included** lists what it brings.
3. In **Repo Configuration**, name the repository after what it will do in your company — `hr-account-provisioning`, not `hr-to-ldap-provisioning` — then create. The Web IDE opens on it.
4. Adapt the routes to your systems if needed. The files and their roles are listed on the [Home](Home) page. Commit.

The repository is a copy, so later changes to the template do not reach it.

## Before the first deployment

- **Secrets** — a stored configuration in Secret Manager holding `LDAP_BIND_PASSWORD`, available in the environment.
- **Kafka topics** — the topics named by `kafka.topic.hr-events`, `kafka.topic.parked`, created on the cluster.
- **Directory** — a service account allowed to add and modify people, move them and change group members; the branches of people, former people and groups, and the placeholder entry for empty groups.
- **Network** — the systems the integration calls reachable from the environment, through a private link for a system inside the company network.

## Deploy it

1. In **Runtime Manager**, go to **Integrations**, choose **Create Integration**, set **Source mode** to **Git** and choose the repository, then a branch in development or a release in test and production.
2. Turn **Expose HTTP Endpoint** off — this integration answers no HTTP call except its health checks — then create.
3. Choose **Bind to environment**.
4. Under **Add Capability**, **Configuration**, add a property file holding the values of the table below for this environment.
5. Under **Add Capability**, **Environment**, add one line per secret, read from the stored configuration — `LDAP_BIND_PASSWORD=secret:<configuration>/<key>`.
6. In **Overview**, open the **Scaling** tab and set the replicas — one, because two would apply the events of one person out of order.
7. Choose **Apply changes**. The environment builds the image from the repository and starts the integration.

A property changed later is applied when the integration restarts; with **Hot Reload** on, a change of the property file restarts it.

## The container image

The project builds its own image with Jib, through the Quarkus extension `quarkus-container-image-jib` declared in its `pom.xml`, so there is no Dockerfile. The image runs Java 21 because the base image is named in the `pom.xml`, `quarkus.jib.base-jvm-image = registry.access.redhat.com/ubi9/openjdk-21-runtime:1.24`. Quarkus would otherwise choose it from the version of the compiled classes. The routes are YAML, so there are none, and it would take Java 17.

```bash
# image in the local Docker engine
mvn package -Dquarkus.container-image.build=true
# image pushed straight to a registry, no Docker engine needed
mvn package -Dquarkus.container-image.build=true -Dquarkus.container-image.push=true \
  -Dquarkus.container-image.image=<registry>/<group>/hr-to-ldap-provisioning:<tag>
```

Without `quarkus.container-image.build=true`, `mvn package` builds the application only. The image settings `quarkus.jib.base-jvm-image`, `quarkus.jib.jvm-additional-arguments` (added to the JVM options Quarkus sets, which `quarkus.jib.jvm-arguments` would replace) and `quarkus.jib.ports` go in `application.properties` or as `-D` options. Dependencies, Quarkus and the application are separate layers, so a change of a route or a mapping replaces only the small application layer.

## Properties

The values in `application.properties` are defaults for running the project locally. In an environment, each is overridden by the property file of the integration, so write there only what differs.

| property | default | definition | explanation | how to change it |
|---|---|---|---|---|
| `ldap.host` | `ldap.example.internal` | Host of the directory. | — | Property file of the integration, one per environment |
| `ldap.port` | `636` | Port of the directory. | 636 with TLS, 389 without. | Property file of the integration, one per environment |
| `ldap.use-ssl` | `true` | Connects with TLS (LDAPS). | Keep `true` outside a test. | Property file of the integration, one per environment |
| `ldap.bind-dn` | `cn=hr-provisioning,ou=services,dc=firefly,dc=example` | Service account the changes are made with. | Allowed to add and modify people, move them, and change group members. | Property file of the integration, one per environment |
| `ldap.bind-password` | `${LDAP_BIND_PASSWORD:}` | Password of the service account. | Read from the environment, never written in the file. | Stored configuration in Secret Manager, given to the integration as the environment variable `LDAP_BIND_PASSWORD` |
| `ldap.timeout` | `10000` | Milliseconds to wait for the directory. | — | Property file of the integration; the default suits most cases |
| `ldap.people-base` | `ou=people,dc=firefly,dc=example` | Branch of the active people. | — | Property file of the integration, one per environment |
| `ldap.former-people-base` | `ou=former-people,dc=firefly,dc=example` | Branch a leaver is moved to. | Keeps the entry, its history and its references, out of the people searched by applications. | Property file of the integration, one per environment |
| `ldap.groups-base` | `ou=groups,dc=firefly,dc=example` | Branch of the groups. | — | Property file of the integration, one per environment |
| `ldap.placeholder-member` | `cn=no-members,ou=groups,dc=firefly,dc=example` | Member put in a group whose last member leaves. | A `groupOfNames` cannot be empty; the placeholder keeps the group without keeping the leaver in it. | Property file of the integration, one per environment |
| `ldap.max-redeliveries` | `3` | Retries when the directory cannot be reached. | After them, the event is parked. | Property file of the integration; the default suits most cases |
| `ldap.redelivery-delay` | `5000` | Milliseconds before the first retry, doubled each time. | — | Property file of the integration; the default suits most cases |
| `kafka.brokers` | `localhost:9092` | Kafka bootstrap servers. | Comma-separated `host:port`. A secured cluster also needs `camel.component.kafka.security-protocol`, `sasl-mechanism` and `sasl-jaas-config` in the same property file, the JAAS configuration from a stored configuration. | Property file of the integration, one per environment |
| `kafka.group-id` | `hr-to-ldap-provisioning` | Consumer group. | — | Property file of the integration, one per environment |
| `kafka.topic.hr-events` | `hr.events` | Topic of the HR events. | Joiners, movers and leavers, as the HR system publishes them. | Property file of the integration, one per environment |
| `kafka.topic.parked` | `hr.events.parked` | Topic of the events not applied. | As received, with `x-parking-reason` and `x-uid`. | Property file of the integration, one per environment |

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
