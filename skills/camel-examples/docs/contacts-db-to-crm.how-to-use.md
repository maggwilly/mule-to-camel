# How to use Customer Database to CRM Sync

[Home](Home) · How to use · [Enterprise use cases](Enterprise-use-cases)

Every RMIA template is used the same way. A repository is created from it, adapted, then deployed as an integration whose settings — properties, secrets, storage, replicas — are given per environment. Only the values differ, listed below.

## Create the project

1. In **Integration Fabric**, go to **Integrations**, create a repository and choose **Create routes from template**.
2. In **Template Selection**, search for *Customer Database to CRM Sync*, or filter on the **RMIA** source, and select it. **What's included** lists what it brings.
3. In **Repo Configuration**, name the repository after what it will do in your company — `customers-to-crm-sync`, not `contacts-db-to-crm` — then create. The Web IDE opens on it.
4. Adapt the routes to your systems if needed. The files and their roles are listed on the [Home](Home) page. Commit.

The repository is a copy, so later changes to the template do not reach it.

## Before the first deployment

- **Secrets** — a stored configuration in Secret Manager holding `DB_PASSWORD`, `CRM_TOKEN`, available in the environment.
- **Network** — the systems the integration calls reachable from the environment, through a private link for a system inside the company network.

## Deploy it

1. In **Runtime Manager**, go to **Integrations**, choose **Create Integration**, set **Source mode** to **Git** and choose the repository, then a branch in development or a release in test and production.
2. Turn **Expose HTTP Endpoint** off — this integration answers no HTTP call except its health checks — then create.
3. Choose **Bind to environment**.
4. Under **Add Capability**, **Configuration**, add a property file holding the values of the table below for this environment.
5. Under **Add Capability**, **Environment**, add one line per secret, read from the stored configuration — `DB_PASSWORD=secret:<configuration>/<key>`, `CRM_TOKEN=secret:<configuration>/<key>`.
6. In **Overview**, open the **Scaling** tab and set the replicas — one, because two runs would read the same batch.
7. Choose **Apply changes**. The environment builds the image from the repository and starts the integration.

A property changed later is applied when the integration restarts; with **Hot Reload** on, a change of the property file restarts it.

## The container image

The project builds its own image with Jib, through the Quarkus extension `quarkus-container-image-jib` declared in its `pom.xml`, so there is no Dockerfile. The image runs Java 21 because the base image is named in the `pom.xml`, `quarkus.jib.base-jvm-image = registry.access.redhat.com/ubi9/openjdk-21-runtime:1.24`. Quarkus would otherwise choose it from the version of the compiled classes. The routes are YAML, so there are none, and it would take Java 17.

```bash
# image in the local Docker engine
mvn package -Dquarkus.container-image.build=true
# image pushed straight to a registry, no Docker engine needed
mvn package -Dquarkus.container-image.build=true -Dquarkus.container-image.push=true \
  -Dquarkus.container-image.image=<registry>/<group>/contacts-db-to-crm:<tag>
```

Without `quarkus.container-image.build=true`, `mvn package` builds the application only. The image settings `quarkus.jib.base-jvm-image`, `quarkus.jib.jvm-additional-arguments` (added to the JVM options Quarkus sets, which `quarkus.jib.jvm-arguments` would replace) and `quarkus.jib.ports` go in `application.properties` or as `-D` options. Dependencies, Quarkus and the application are separate layers, so a change of a route or a mapping replaces only the small application layer.

## Properties

The values in `application.properties` are defaults for running the project locally. In an environment, each is overridden by the property file of the integration, so write there only what differs.

| property | default | definition | explanation | how to change it |
|---|---|---|---|---|
| `sync.period` | `300000` | Milliseconds between two runs. | — | Property file of the integration; the default suits most cases |
| `sync.delay` | `10000` | Milliseconds before the first run after start-up. | — | Property file of the integration; the default suits most cases |
| `sync.batch-size` | `200` | Customers read per run. | With `crm.max-calls-per-second`, sets how long a run lasts. For example, 200 at 5 per second is 40 s. | Property file of the integration; the default suits most cases |
| `crm.url` | `https://api.crm.example/crm/v1` | Base address of the CRM API. | The routes add the paths of the API (`/contacts`, `/leads`, `/deals`) to it. | Property file of the integration, one per environment |
| `crm.token` | `${CRM_TOKEN:}` | Bearer token of the CRM API. | Sent as `Authorization: Bearer`. A CRM that issues OAuth tokens needs a token refreshed outside the integration, or a call to its token endpoint added before each call. | Stored configuration in Secret Manager, given to the integration as the environment variable `CRM_TOKEN` |
| `crm.max-calls-per-second` | `5` | Rate the CRM is called at. | Under the rate limit of the CRM plan, leaving room for its other users. | Property file of the integration; the default suits most cases |
| `crm.max-redeliveries` | `3` | Retries of a contact the CRM cannot take now. | After them, the contact goes to `sync_errors`. | Property file of the integration; the default suits most cases |
| `crm.redelivery-delay` | `2000` | Milliseconds before the first retry, doubled each time. | — | Property file of the integration; the default suits most cases |
| `quarkus.datasource.jdbc.url` | `jdbc:postgresql://localhost:5432/customers` | JDBC address of the database. | `jdbc:postgresql://<host>:<port>/<database>`; add `?sslmode=require` for a database that requires TLS. | Property file of the integration, one per environment |
| `quarkus.datasource.username` | `sync` | Database user. | The user needs the rights the migrations and the queries use, enough to create the tables once, then read and write them. | Property file of the integration, one per environment |
| `quarkus.datasource.password` | `${DB_PASSWORD:}` | Password of the database user. | Read from the environment, never written in the file. | Stored configuration in Secret Manager, given to the integration as the environment variable `DB_PASSWORD` |
| `quarkus.flyway.migrate-at-start` | `true` | Applies the migrations of `db/migration` at start-up. | Creates the tables the routes use, and upgrades them when a new migration is added. Set it to `false` only when a DBA applies the migrations. | Property file of the integration; the default suits most cases |

### Properties of the project

Kept as they are; listed so that their role is known.

| property | value | definition | explanation |
|---|---|---|---|
| `camel.main.routes-include-pattern` | `classpath:routes/*.camel.yaml` | Files Camel loads as routes. | Every `routes/*.camel.yaml` file is loaded; a route written elsewhere is ignored. |
| `quarkus.datasource.db-kind` | `postgresql` | Kind of database. | The driver and the migrations are written for PostgreSQL. |
| `quarkus.datasource.devservices.enabled` | `false` | Stops Quarkus from starting a database container of its own in dev mode. | The integration always uses the database it is given. |
| `quarkus.flyway.baseline-on-migrate` | `true` | Accepts a database that already has tables. | The customer tables exist before the integration, so Flyway starts its history next to them instead of refusing the schema. |
| `quarkus.flyway.baseline-version` | `0` | Version given to the existing schema. | `0`, so that the migration `V1` of the template still runs. |
| `quarkus.otel.metrics.enabled` | `true` | Exports the metrics through OpenTelemetry. | Monitoring reads the route and JVM metrics from there. |

## Changing more than a value

- **A system, a path, a mapping** — change the route or the mapping file in the repository, commit, and apply a new build, because a property changes a value and leaves the flow as it is.
- **A property of your own** — add it to `application.properties` with a default, read it as `{{name}}` in a route, and set it per environment like the others.
- **A Camel component option** — any `camel.component.<component>.<option>` written in the property file configures that component, without changing the routes.
- **The error handling** — in the `configuration-*.camel.yaml` files, which set the exceptions retried, their number and delay, and where a message goes after them.
