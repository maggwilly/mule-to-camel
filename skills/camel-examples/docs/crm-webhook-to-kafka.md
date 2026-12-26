# CRM webhooks to Kafka with a shared token, a schema, duplicate events and routing by event family

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

A CRM announces its changes by calling a webhook, for instance for a contact created or a deal won.
It sends again when it is not sure the call arrived, and it gives up after a few
failures. This integration accepts those calls quickly, refuses the ones that do
not come from the CRM, answers duplicates without publishing them twice, and
puts each event on the topic of its family, keyed by the CRM record, so that the
events of one record stay in order.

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

## Error handling

| what happens | the CRM gets |
|---|---|
| wrong or missing token | 401; the body is not even validated |
| event without `eventId`, `type`, `occurredAt` or `data.id` | 400 |
| the same `eventId` again | 200 `duplicate`, nothing published |
| Kafka cannot take the event within `kafka.max-block-ms` | 503 with `Retry-After: 30`; the event is removed from the received ones |
| the CRM sends it again once Kafka is back | 202, published |

### Forgetting an event that was not published

The idempotent repository records an event as received when the route ends
well. A Kafka failure is handled (the route answers 503), so the route ends
well. Without the `remove`, the CRM's next attempt would be taken for a
duplicate and the event lost. Stopping Kafka in a test gave a 503, then the resend was
published and the third send answered as a duplicate.

### The memory of received events

`receivedEvents` is a `MemoryIdempotentRepository` of 1000 ids, lost on restart, so
an event resent after a restart is published again. Consumers should use
`eventId` too; for a durable memory, use a JDBC or Redis repository instead.

## The token

The token is compared as it is sent. A CRM that signs its webhooks (an HMAC of
the body) should be checked that way instead; Camel's YAML DSL has no HMAC
function, which needs a small processor.

## Configuration

| property | default | what it is |
|---|---|---|
| `webhook.token` | `${CRM_WEBHOOK_TOKEN}` | expected value of `X-Webhook-Token` |
| `kafka.brokers` | `localhost:9092` | bootstrap servers |
| `kafka.topic.contacts` / `kafka.topic.deals` / `kafka.topic.other` | `crm.contacts` / `crm.deals` / `crm.events.other` | topics |
| `kafka.max-block-ms`, `request-timeout-ms`, `delivery-timeout-ms` | `5000`, `5000`, `10000` | kept short, so that the CRM gets its answer before it times out |

## Running it locally, with Nisshi as the broker

```bash
docker run -d --name nisshi -p 9092:9092 ghcr.io/nisshi-io/nisshi:latest broker --listener-url tcp://0.0.0.0:9092 --advertised-listener-url tcp://localhost:9092 --storage-engine memory://nisshi/
for t in crm.contacts crm.deals crm.events.other; do docker exec nisshi /nisshi topic create $t --partitions 1; done
mvn package
CRM_WEBHOOK_TOKEN=s3cret java -jar target/quarkus-app/quarkus-run.jar
curl -i -H 'Content-Type: application/json' -H 'X-Webhook-Token: s3cret' \
  -d '{"eventId":"evt-1","type":"deal.won","occurredAt":"2026-11-26T20:00:00Z","data":{"id":"D-77"}}' \
  http://localhost:8080/webhooks/crm
```

## Deploying on RMIA Platform

Create the integration from this template, keep the token in Secret Manager as
`CRM_WEBHOOK_TOKEN`, publish `/webhooks/crm` on a gateway in API Manager, and
give the CRM that address and token.
