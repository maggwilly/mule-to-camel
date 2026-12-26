# How to use UBL E-Invoices to the ERP

[Home](Home) · How to use · [Enterprise use cases](Enterprise-use-cases)

Every RMIA template is used the same way. A repository is created from it, adapted, then deployed as an integration whose settings — properties, secrets, storage, replicas — are given per environment. Only the values differ, listed below.

## Create the project

1. In **Integration Fabric**, go to **Integrations**, create a repository and choose **Create routes from template**.
2. In **Template Selection**, search for *UBL E-Invoices to the ERP*, or filter on the **RMIA** source, and select it. **What's included** lists what it brings.
3. In **Repo Configuration**, name the repository after what it will do in your company — `supplier-einvoices`, not `ubl-invoice-to-erp` — then create. The Web IDE opens on it.
4. Adapt the routes to your systems if needed. The files and their roles are listed on the [Home](Home) page. Commit.

The repository is a copy, so later changes to the template do not reach it.

## Before the first deployment

- **Secrets** — a stored configuration in Secret Manager holding `ERP_TOKEN`, available in the environment.
- **Network** — the systems the integration calls reachable from the environment, through a private link for a system inside the company network.

## Deploy it

1. In **Runtime Manager**, go to **Integrations**, choose **Create Integration**, set **Source mode** to **Git** and choose the repository, then a branch in development or a release in test and production.
2. Keep **Expose HTTP Endpoint** on, then create.
3. Choose **Bind to environment**.
4. Under **Add Capability**, **Configuration**, add a property file holding the values of the table below for this environment.
5. Under **Add Capability**, **Environment**, add one line per secret, read from the stored configuration — `ERP_TOKEN=secret:<configuration>/<key>`.
6. In **Overview**, open the **Scaling** tab and set the replicas — one; with more, the ERP Idempotency-Key is what refuses an invoice sent to two replicas at once.
7. Choose **Apply changes**. The environment builds the image from the repository and starts the integration.
8. To call it from outside the environment, publish it on a gateway in **API Manager**.

A property changed later is applied when the integration restarts; with **Hot Reload** on, a change of the property file restarts it.

## The container image

The project builds its own image with Jib, through the Quarkus extension `quarkus-container-image-jib` declared in its `pom.xml`, so there is no Dockerfile. The image runs Java 21 because the base image is named in the `pom.xml`, `quarkus.jib.base-jvm-image = registry.access.redhat.com/ubi9/openjdk-21-runtime:1.24`. Quarkus would otherwise choose it from the version of the compiled classes. The routes are YAML, so there are none, and it would take Java 17.

```bash
# image in the local Docker engine
mvn package -Dquarkus.container-image.build=true
# image pushed straight to a registry, no Docker engine needed
mvn package -Dquarkus.container-image.build=true -Dquarkus.container-image.push=true \
  -Dquarkus.container-image.image=<registry>/<group>/ubl-invoice-to-erp:<tag>
```

Without `quarkus.container-image.build=true`, `mvn package` builds the application only. The image settings `quarkus.jib.base-jvm-image`, `quarkus.jib.jvm-additional-arguments` (added to the JVM options Quarkus sets, which `quarkus.jib.jvm-arguments` would replace) and `quarkus.jib.ports` go in `application.properties` or as `-D` options. Dependencies, Quarkus and the application are separate layers, so a change of a route or a mapping replaces only the small application layer.

## Properties

The values in `application.properties` are defaults for running the project locally. In an environment, each is overridden by the property file of the integration, so write there only what differs.

| property | default | definition | explanation | how to change it |
|---|---|---|---|---|
| `quarkus.http.limits.max-body-size` | `20M` | Largest request body accepted. | Raised for invoices that carry their PDF inside the XML; a larger body is refused with 413. | Property file of the integration; the default suits most cases |
| `erp.url` | `https://erp.example.internal/erp/v1` | Base address of the ERP API. | The invoices are posted to `<url>/supplier-invoices`. | Property file of the integration, one per environment |
| `erp.token` | `${ERP_TOKEN:}` | Bearer token of the ERP API. | Read from the environment, never written in the file. | Stored configuration in Secret Manager, given to the integration as the environment variable `ERP_TOKEN` |
| `erp.timeout` | `10000` | Milliseconds before an ERP call is abandoned and retried. | Keep the retries within the timeout of the sender. | Property file of the integration; the default suits most cases |
| `erp.max-redeliveries` | `3` | Retries of an ERP call that failed for now (429, 5xx, network). | After them, the sender gets 503 with `Retry-After: 120`. | Property file of the integration; the default suits most cases |
| `erp.redelivery-delay` | `1000` | Milliseconds before the first retry, doubled each time. | — | Property file of the integration; the default suits most cases |

### Properties of the project

Kept as they are; listed so that their role is known.

| property | value | definition | explanation |
|---|---|---|---|
| `camel.main.routes-include-pattern` | `classpath:routes/*.camel.yaml` | Files Camel loads as routes. | Every `routes/*.camel.yaml` file is loaded; a route written elsewhere is ignored. |
| `camel.rest.component` | `platform-http` | HTTP server the REST DSL runs on. | `platform-http` is the server of the runtime, the one the platform exposes. |
| `quarkus.http.port` | `8080` | Port the integration listens on. | The platform routes the traffic of the integration to this port. |
| `quarkus.otel.metrics.enabled` | `true` | Exports the metrics through OpenTelemetry. | Monitoring reads the route and JVM metrics from there. |

## Changing more than a value

- **A system, a path, a mapping** — change the route or the mapping file in the repository, commit, and apply a new build, because a property changes a value and leaves the flow as it is.
- **A property of your own** — add it to `application.properties` with a default, read it as `{{name}}` in a route, and set it per environment like the others.
- **A Camel component option** — any `camel.component.<component>.<option>` written in the property file configures that component, without changing the routes.
- **The error handling** — in the `configuration-*.camel.yaml` files, which set the exceptions retried, their number and delay, and where a message goes after them.
