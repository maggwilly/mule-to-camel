# crm-webhook-to-kafka

Receives the CRM's outgoing webhooks, checks their token and their form, drops
the ones received already, and publishes the others to one Kafka topic per
family of events. When Kafka cannot take an event, the CRM is told to send it
again.

```
POST /webhooks/crm ──▶ token? 401 ──▶ schema? 400 ──▶ already received? 200
  ──▶ contact.* → {{kafka.topic.contacts}} · deal.* → {{kafka.topic.deals}} · other → {{kafka.topic.other}}
  ──▶ 202 · Kafka down → 503 + Retry-After, event forgotten so that the resend is published
```

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/beans.camel.yaml` | beans: `receivedEvents` |
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: Publishing handles none of its errors, so that the receiving route sees a Kafka failure and answers 503. |
| `routes/configuration-kafka-unavailable.camel.yaml` | error handling `kafka-unavailable`: When Kafka cannot take the event, it is forgotten as received and the CRM is told to send it again, which it does on its own. |
| `routes/route-publish-crm-event.camel.yaml` | route `publish-crm-event`: Publishes the event to the topic of its family, keyed by the CRM record it is about, so that the events of one record stay in order. |
| `routes/route-receive-crm-event.camel.yaml` | route `receive-crm-event`: Checks who sent the event and that it is well formed, drops one already received, and publishes the others to the topic of their family. |
| `routes/webhooks-api.camel.yaml` | REST contract: POST /webhooks/crm |
| `schema/crm-event.schema.json` | JSON Schema the input is validated against |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `webhook.token` | `${CRM_WEBHOOK_TOKEN}` | shared token the CRM sends in `X-Webhook-Token` |
| `kafka.topic.contacts` / `deals` / `other` | `crm.contacts` / `crm.deals` / `crm.events.other` | topics |

The full documentation is in the wiki of this repository.
