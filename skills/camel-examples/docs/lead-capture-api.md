# Lead capture API to the CRM with validation, consent, deduplication and rate-limited retries

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

The landing page, the webinar platform or the trade-show app sends a lead. Before
it reaches the CRM, the lead is checked, refused when the person did not consent,
normalised, and matched against the contacts the CRM already has, so that sales
does not get a second record for a known person. A CRM that throttles or fails
is retried; a lead that still cannot be taken is never dropped silently, since the
caller is told to send it again.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-crm-unavailable.camel.yaml` | error handling `crm-unavailable`: A CRM that limits the rate or fails is asked again with an exponential back-off; when it still cannot take the lead, the caller is told to come bac... |
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: The CRM calls handle none of their errors, so that the lead route retries each call as a whole. |
| `routes/leads-api.camel.yaml` | REST contract: POST /api/leads |
| `routes/route-capture-lead.camel.yaml` | route `capture-lead`: Validates the form, refuses a lead without consent, and either points to the contact the CRM already knows or creates the lead. |
| `routes/route-create-lead.camel.yaml` | route `create-lead`: Records the lead in the CRM. |
| `routes/route-crm-call.camel.yaml` | route `crm-call`: One POST to the CRM API. |
| `routes/route-find-contact.camel.yaml` | route `find-contact`: Asks the CRM whether a contact already has this e-mail address. |
| `mapping/lead.jsonata` | JSONata mapping |
| `schema/lead.schema.json` | JSON Schema the input is validated against |
| `application.properties` | configuration, every value overridable per environment |

## Error handling

| what happens | the caller gets |
|---|---|
| the form does not follow the schema | 400, every error in `detail` |
| consent is false | 422; the CRM is not called |
| e-mail already known in the CRM | 200 `known`, the contact id; no lead created |
| CRM answers 429 or 503 once | the HTTP client retries once by itself, honouring `Retry-After`; then 201 |
| CRM keeps failing | retried `crm.max-redeliveries` times with a doubling delay, then 503 with `Retry-After: 60`, logged `lead.not_taken` |
| CRM refuses the lead (other 4xx) | 502 `crm.refused`, logged with the CRM's answer |

### Two retry layers

Apache HttpClient 5, under `camel-http`, already retries a 429 or a 503 once,
honouring the `Retry-After` the CRM sends. Camel's retries come on top, with
their own back-off, for failures that last longer.

### Why the CRM calls are outside the try block

Camel turns a route's error handler off inside `doTry`. The validation is in a
`doTry` to answer 400; the CRM calls come after it, so that the retries and the
503 of `crm-unavailable` apply to them. Put inside the `doTry`, a failing CRM
gave an empty 503 and no retry in the tests.

## Configuration

| property | default | what it is |
|---|---|---|
| `crm.url` | `https://api.crm.example/crm/v1` | base URL of the CRM API |
| `crm.token` | `${CRM_TOKEN}` | bearer token |
| `crm.max-redeliveries` | `3` | Camel retries of a CRM call |
| `crm.redelivery-delay` | `1000` | first retry delay, doubled each time |

The JSON Schema checks the e-mail with a pattern rather than the `email` format,
because the format checks the domain against the list of known top-level domains, and
refuses a new one or a test domain such as `.example`.

## Running it locally, with WireMock as the CRM

```bash
docker run -d --name crm -p 18089:8080 wiremock/wiremock:3.9.1 --global-response-templating
mvn package
CRM_TOKEN=test java -Dcrm.url=http://localhost:18089/crm/v1 -jar target/quarkus-app/quarkus-run.jar
curl -i -H 'Content-Type: application/json' \
  -d '{"email":"ada@firefly.example","firstName":"Ada","lastName":"Byron","company":"Firefly","consent":true}' \
  http://localhost:8080/api/leads
```

Stub `POST /crm/v1/contacts/search` (one known address) and `POST /crm/v1/leads`
(201, one address answering 429 once, one answering 503) to see every case.

## Deploying on RMIA Platform

Create the integration from this template, keep the CRM token in Secret Manager
as `CRM_TOKEN`, and publish the API on a gateway in API Manager, with a rate
limit policy, because a public form is a target for bots.
