# lead-capture-api

The API behind a web form. The lead is checked, refused without consent,
normalised, matched against the contacts the CRM already knows, and created in
the CRM. A CRM that limits the rate or fails is retried; when it still cannot
take the lead, the form is told to send it again later.

```
POST /api/leads ──▶ json-validator ──▶ consent? ──▶ jsonata (normalise)
  ──▶ CRM contact search by e-mail ──▶ known → 200 · new → POST lead → 201
CRM 429/5xx → retried · still failing → 503 + Retry-After
```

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

| property | default | what it is |
|---|---|---|
| `crm.url` / `CRM_TOKEN` | `https://api.crm.example/crm/v1` | CRM API and its bearer token |
| `crm.max-redeliveries` / `crm.redelivery-delay` | `3` / `1000` | retries of a CRM call |

The full documentation is in the wiki of this repository.
