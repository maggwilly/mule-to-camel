# How to use Snowflake Scores to Salesforce (Reverse ETL)

[Home](Home) · How to use · [Enterprise use cases](Enterprise-use-cases)

Every RMIA template is used the same way. A repository is created from it, adapted, then deployed as an integration whose settings — properties, secrets, storage, replicas — are given per environment. Only the values differ, listed below.

## Create the project

1. In **Integration Fabric**, go to **Integrations**, create a repository and choose **Create routes from template**.
2. In **Template Selection**, search for *Snowflake Scores to Salesforce (Reverse ETL)*, or filter on the **RMIA** source, and select it. **What's included** lists what it brings.
3. In **Repo Configuration**, name the repository after what it will do in your company — `scores-to-salesforce`, not `snowflake-to-salesforce` — then create. The Web IDE opens on it.
4. Adapt the routes to your systems if needed. The files and their roles are listed on the [Home](Home) page. Commit.

The repository is a copy, so later changes to the template do not reach it.

## Before the first deployment

- **Secrets** — a stored configuration in Secret Manager holding `SNOWFLAKE_ACCOUNT`, `SF_CLIENT_ID`, `SF_CLIENT_SECRET`, available in the environment.
- **File** — the Snowflake private key at the `private_key_file` of the JDBC address, as a stored configuration mounted in the integration.
- **Snowflake** — a service user with its RSA public key, a role allowed to read the scores and write `SYNC_STATE` and `SYNC_ERRORS`, created with `db/snowflake/create-tables.sql`.
- **Salesforce** — the custom fields on Account (`ERP_Id__c` External ID and Unique, `Churn_Risk__c`, `Lifetime_Value__c`, `Segment__c`); a connected app with the client credentials flow.
- **JVM option** — `--add-opens=java.base/java.nio=ALL-UNNAMED` in the JVM setting.
- **Network** — the systems the integration calls reachable from the environment, through a private link for a system inside the company network.

## Deploy it

1. In **Runtime Manager**, go to **Integrations**, choose **Create Integration**, set **Source mode** to **Git** and choose the repository, then a branch in development or a release in test and production.
2. Turn **Expose HTTP Endpoint** off — this integration answers no HTTP call except its health checks — then create.
3. Choose **Bind to environment**.
4. Under **Add Capability**, **Configuration**, add a property file holding the values of the table below for this environment.
5. Under **Add Capability**, **Environment**, add one line per secret, read from the stored configuration — `SNOWFLAKE_ACCOUNT=secret:<configuration>/<key>`, `SF_CLIENT_ID=secret:<configuration>/<key>`, `SF_CLIENT_SECRET=secret:<configuration>/<key>`.
6. Under **Add Capability**, **Volumes**, mount the stored configuration that holds the Snowflake private key at the `private_key_file` of the JDBC address.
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
  -Dquarkus.container-image.image=<registry>/<group>/snowflake-to-salesforce:<tag>
```

Without `quarkus.container-image.build=true`, `mvn package` builds the application only. The image settings `quarkus.jib.base-jvm-image`, `quarkus.jib.jvm-additional-arguments` (added to the JVM options Quarkus sets, which `quarkus.jib.jvm-arguments` would replace) and `quarkus.jib.ports` go in `application.properties` or as `-D` options. Dependencies, Quarkus and the application are separate layers, so a change of a route or a mapping replaces only the small application layer.

## Properties

The values in `application.properties` are defaults for running the project locally. In an environment, each is overridden by the property file of the integration, so write there only what differs.

| property | default | definition | explanation | how to change it |
|---|---|---|---|---|
| `quarkus.datasource.jdbc.url` | `jdbc:snowflake://${SNOWFLAKE_ACCOUNT:myorg-myaccount}.snowflakecomputing.com/?db=ANALYTICS&schema=CUSTOMER&warehouse=CAMELX_WH&role=CAMELX_REVERSE_ETL&authenticator=SNOWFLAKE_JWT&private_key_file=/deployments/snowflake/rsa_key.p8&JDBC_QUERY_RESULT_FORMAT=JSON` | JDBC address of Snowflake, with database, schema, warehouse, role and key-pair authentication. | `jdbc:snowflake://<org>-<account>.snowflakecomputing.com/?db=…&schema=…&warehouse=…&role=…&authenticator=SNOWFLAKE_JWT&private_key_file=<path>&JDBC_QUERY_RESULT_FORMAT=JSON`; the account comes from `SNOWFLAKE_ACCOUNT`. | Property file of the integration, one per environment |
| `quarkus.datasource.username` | `CAMELX_REVERSE_ETL` | Snowflake user of the integration. | A service user (`TYPE = SERVICE`) with an RSA public key, no password. | Property file of the integration, one per environment |
| `quarkus.datasource.jdbc.min-size` | `0` | Connections kept open. | — | Property file of the integration; the default suits most cases |
| `quarkus.datasource.jdbc.max-size` | `2` | Most connections open at once. | Each open connection is a Snowflake session; a warehouse is billed for the time it runs queries, whatever the number of connections. | Property file of the integration; the default suits most cases |
| `camel.component.salesforce.login-url` | `https://mycompany.my.salesforce.com` | Address the integration logs in at. | The My Domain URL of the org (`https://<domain>.my.salesforce.com`), which the client credentials flow requires; for a sandbox, its own My Domain URL. | Property file of the integration, one per environment |
| `camel.component.salesforce.client-id` | `${SF_CLIENT_ID:}` | Consumer key of the connected app. | Read from the environment, never written in the file. | Stored configuration in Secret Manager, given to the integration as the environment variable `SF_CLIENT_ID` |
| `camel.component.salesforce.client-secret` | `${SF_CLIENT_SECRET:}` | Consumer secret of the connected app. | Read from the environment, never written in the file. | Stored configuration in Secret Manager, given to the integration as the environment variable `SF_CLIENT_SECRET` |
| `camel.component.salesforce.api-version` | `62.0` | Salesforce API version used. | Change it when the org and the Camel component both support a newer one. | Property file of the integration; the default suits most cases |
| `snowflake.scores-table` | `CUSTOMER_SCORES` | Table of the scores computed by the data team. | Read by `SCORED_AT` and `ERP_ID`; a view works as well. | Property file of the integration, one per environment |
| `sync.cron` | `0 0 6 * * ?` | When a run starts, as a Quartz cron expression. | `0 0 6 * * ?` is every day at 06:00, after the nightly scoring. | Property file of the integration, one per environment |
| `sync.batch-size` | `50000` | Scores sent per run, in one job. | — | Property file of the integration; the default suits most cases |
| `sync.poll-delay` | `10000` | Milliseconds between two checks of the Salesforce job. | — | Property file of the integration; the default suits most cases |
| `sync.max-polls` | `180` | Checks after which the run gives up waiting for the job. | The position does not move, so the next run sends the same scores again. | Property file of the integration; the default suits most cases |
| `salesforce.object` | `Account` | Salesforce object written. | — | Property file of the integration, one per environment |
| `salesforce.external-id-field` | `ERP_Id__c` | Field the upsert matches records on. | A custom field marked External ID and Unique. | Property file of the integration, one per environment |

### Properties of the project

Kept as they are; listed so that their role is known.

| property | value | definition | explanation |
|---|---|---|---|
| `camel.main.routes-include-pattern` | `classpath:routes/*.camel.yaml` | Files Camel loads as routes. | Every `routes/*.camel.yaml` file is loaded; a route written elsewhere is ignored. |
| `quarkus.otel.metrics.enabled` | `true` | Exports the metrics through OpenTelemetry. | Monitoring reads the route and JVM metrics from there. |
| `quarkus.datasource.db-kind` | `other` | Kind of database. | The driver and the migrations are written for PostgreSQL. |
| `quarkus.datasource.jdbc.driver` | `net.snowflake.client.jdbc.SnowflakeDriver` | JDBC driver class. | The Snowflake driver; `db-kind = other` because Quarkus has no Snowflake kind. |
| `quarkus.datasource.devservices.enabled` | `false` | Stops Quarkus from starting a database container of its own in dev mode. | The integration always uses the database it is given. |
| `camel.component.salesforce.authentication-type` | `CLIENT_CREDENTIALS` | OAuth flow used to log in to Salesforce. | `CLIENT_CREDENTIALS`: a connected app with the client credentials flow enabled and a run-as user. `JWT` needs a keystore instead of a secret. |

## Changing more than a value

- **A system, a path, a mapping** — change the route or the mapping file in the repository, commit, and apply a new build, because a property changes a value and leaves the flow as it is.
- **A property of your own** — add it to `application.properties` with a default, read it as `{{name}}` in a route, and set it per environment like the others.
- **A Camel component option** — any `camel.component.<component>.<option>` written in the property file configures that component, without changing the routes.
- **The error handling** — in the `configuration-*.camel.yaml` files, which set the exceptions retried, their number and delay, and where a message goes after them.
