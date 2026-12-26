# How to use Nightly CRM Export to S3

[Home](Home) · How to use · [Enterprise use cases](Enterprise-use-cases)

Every RMIA template is used the same way. A repository is created from it, adapted, then deployed as an integration whose settings — properties, secrets, storage, replicas — are given per environment. Only the values differ, listed below.

## Create the project

1. In **Integration Fabric**, go to **Integrations**, create a repository and choose **Create routes from template**.
2. In **Template Selection**, search for *Nightly CRM Export to S3*, or filter on the **RMIA** source, and select it. **What's included** lists what it brings.
3. In **Repo Configuration**, name the repository after what it will do in your company — `crm-nightly-export`, not `crm-export-to-s3` — then create. The Web IDE opens on it.
4. Adapt the routes to your systems if needed. The files and their roles are listed on the [Home](Home) page. Commit.

The repository is a copy, so later changes to the template do not reach it.

## Before the first deployment

- **Secrets** — a stored configuration in Secret Manager holding `CRM_TOKEN`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, available in the environment.
- **Buckets** — the buckets named by `s3.bucket`, and an account that can read and write them.
- **Network** — the systems the integration calls reachable from the environment, through a private link for a system inside the company network.

## Deploy it

1. In **Runtime Manager**, go to **Integrations**, choose **Create Integration**, set **Source mode** to **Git** and choose the repository, then a branch in development or a release in test and production.
2. Turn **Expose HTTP Endpoint** off — this integration answers no HTTP call except its health checks — then create.
3. Choose **Bind to environment**.
4. Under **Add Capability**, **Configuration**, add a property file holding the values of the table below for this environment.
5. Under **Add Capability**, **Environment**, add one line per secret, read from the stored configuration — `CRM_TOKEN=secret:<configuration>/<key>`, `S3_ACCESS_KEY=secret:<configuration>/<key>`, `S3_SECRET_KEY=secret:<configuration>/<key>`.
6. In **Overview**, open the **Scaling** tab and set the replicas — one, because each replica would run the export.
7. Choose **Apply changes**. The environment builds the image from the repository and starts the integration.

A property changed later is applied when the integration restarts; with **Hot Reload** on, a change of the property file restarts it.

## The container image

The project builds its own image with Jib, through the Quarkus extension `quarkus-container-image-jib` declared in its `pom.xml`, so there is no Dockerfile. The image runs Java 21 because the base image is named in the `pom.xml`, `quarkus.jib.base-jvm-image = registry.access.redhat.com/ubi9/openjdk-21-runtime:1.24`. Quarkus would otherwise choose it from the version of the compiled classes. The routes are YAML, so there are none, and it would take Java 17.

```bash
# image in the local Docker engine
mvn package -Dquarkus.container-image.build=true
# image pushed straight to a registry, no Docker engine needed
mvn package -Dquarkus.container-image.build=true -Dquarkus.container-image.push=true \
  -Dquarkus.container-image.image=<registry>/<group>/crm-export-to-s3:<tag>
```

Without `quarkus.container-image.build=true`, `mvn package` builds the application only. The image settings `quarkus.jib.base-jvm-image`, `quarkus.jib.jvm-additional-arguments` (added to the JVM options Quarkus sets, which `quarkus.jib.jvm-arguments` would replace) and `quarkus.jib.ports` go in `application.properties` or as `-D` options. Dependencies, Quarkus and the application are separate layers, so a change of a route or a mapping replaces only the small application layer.

## Properties

The values in `application.properties` are defaults for running the project locally. In an environment, each is overridden by the property file of the integration, so write there only what differs.

| property | default | definition | explanation | how to change it |
|---|---|---|---|---|
| `export.cron` | `0 0 2 * * ?` | When the export runs, as a Quartz cron expression. | The six fields are seconds, minutes, hours, day of month, month and day of week; `0 0 2 * * ?` is every day at 02:00, in the time zone of the runtime. | Property file of the integration, one per environment |
| `export.page-size` | `100` | Contacts per page. | Within the largest page the CRM API accepts. | Property file of the integration; the default suits most cases |
| `export.max-pages` | `10000` | Safety limit on the pages read. | Stops a CRM that always says there is more. | Property file of the integration; the default suits most cases |
| `crm.url` | `https://api.crm.example/crm/v1` | Base address of the CRM API. | The routes add the paths of the API (`/contacts`, `/leads`, `/deals`) to it. | Property file of the integration, one per environment |
| `crm.token` | `${CRM_TOKEN:}` | Bearer token of the CRM API. | Sent as `Authorization: Bearer`. A CRM that issues OAuth tokens needs a token refreshed outside the integration, or a call to its token endpoint added before each call. | Stored configuration in Secret Manager, given to the integration as the environment variable `CRM_TOKEN` |
| `crm.max-redeliveries` | `3` | Retries of a page that failed for now. | After them, the export stops and nothing is written. | Property file of the integration; the default suits most cases |
| `crm.redelivery-delay` | `5000` | Milliseconds before the first retry, doubled each time. | — | Property file of the integration; the default suits most cases |
| `s3.region` | `eu-west-3` | AWS region of the buckets. | For an S3-compatible store, any region the store accepts. | Property file of the integration, one per environment |
| `s3.access-key` | `${S3_ACCESS_KEY:}` | Access key of the S3 account. | Read from the environment, never written in the file. | Stored configuration in Secret Manager, given to the integration as the environment variable `S3_ACCESS_KEY` |
| `s3.secret-key` | `${S3_SECRET_KEY:}` | Secret key of the S3 account. | Read from the environment, never written in the file. | Stored configuration in Secret Manager, given to the integration as the environment variable `S3_SECRET_KEY` |
| `s3.override-endpoint` | `false` | Uses `s3.endpoint` instead of the AWS address. | `true` for MinIO, Ceph, Scaleway, OVHcloud or another S3-compatible store. | Property file of the integration, one per environment |
| `s3.endpoint` | `https://s3.eu-west-3.amazonaws.com` | Address of the S3 store. | Read only when `s3.override-endpoint` is `true`. | Property file of the integration, one per environment |
| `s3.force-path-style` | `false` | Addresses buckets as `<endpoint>/<bucket>` instead of `<bucket>.<endpoint>`. | `true` for most S3-compatible stores. | Property file of the integration, one per environment |
| `s3.bucket` | `crm-exports` | Bucket the export is written to. | Keys are `exports/contacts/date=YYYY-MM-DD/contacts-HHmmss.jsonl`. | Property file of the integration, one per environment |

### Properties of the project

Kept as they are; listed so that their role is known.

| property | value | definition | explanation |
|---|---|---|---|
| `camel.main.routes-include-pattern` | `classpath:routes/*.camel.yaml` | Files Camel loads as routes. | Every `routes/*.camel.yaml` file is loaded; a route written elsewhere is ignored. |
| `quarkus.otel.metrics.enabled` | `true` | Exports the metrics through OpenTelemetry. | Monitoring reads the route and JVM metrics from there. |

## Changing more than a value

- **A system, a path, a mapping** — change the route or the mapping file in the repository, commit, and apply a new build, because a property changes a value and leaves the flow as it is.
- **A property of your own** — add it to `application.properties` with a default, read it as `{{name}}` in a route, and set it per environment like the others.
- **A Camel component option** — any `camel.component.<component>.<option>` written in the property file configures that component, without changing the routes.
- **The error handling** — in the `configuration-*.camel.yaml` files, which set the exceptions retried, their number and delay, and where a message goes after them.
