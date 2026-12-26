# Salesforce Change Data Capture to Kafka over the Pub/Sub API with one record per change and the replay id kept across restarts

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

Systems outside Salesforce need to know when an account, a contact or an
opportunity changes, as it happens, without polling the Salesforce API. Change
Data Capture publishes those changes; the Pub/Sub API streams them over gRPC.
The integration subscribes, turns each change event into one record per changed
Salesforce record, publishes it to the topic of its object, and keeps the replay
id of the last event published, so that a restart neither loses nor republishes
a day of changes.

`salesforce:pubSubSubscribe:{{salesforce.channel}}` (replay preset and id from
the saved position) → JSONata `mapping/change-event.jsonata` → `split`, one
record per id of `recordIds` → `kafka:salesforce.<Object>`, key = record id →
replay id written to `replay.properties` on the volume.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-change-failures.camel.yaml` | error handling `change-failures`: Kafka unreachable holds the subscription back until it answers again, so that no change is lost; an event that cannot be read goes to the error top... |
| `routes/route-change-event.camel.yaml` | route `change-event`: Turns one change event into one record per changed Salesforce record, published to the topic of its object and keyed by the record id, then keeps t... |
| `routes/route-keep-position.camel.yaml` | route `keep-position`: Writes the replay id of the last event published into a property file on the volume, read at start-up, so that the subscription resumes after it in... |
| `routes/route-subscribe-changes.camel.yaml` | route `subscribe-changes`: Subscribes to the Change Data Capture events of Salesforce through the Pub/Sub API, from the last event published when the integration has one, oth... |
| `mapping/change-event.jsonata` | JSONata mapping |
| `application.properties` | configuration, every value overridable per environment |

## What is published

```json
{"object":"Account","recordId":"001Hn00001ABCDEFGH","operation":"update","gap":false,
 "changedFields":["0x400002"],"commitTimestamp":"2026-11-26T13:35:00.000Z","commitUser":"005Hn00000AbCdEFGH",
 "transactionKey":"00057a2b-…","sequence":1,
 "fields":{"Industry":"Manufacturing","LastModifiedDate":1795700100000,"Name":"Firefly Industries SA"}}
```

with the headers `sf-replay-id` and `sf-change-type`. One event can carry
several records changed in the same transaction (`recordIds`); each becomes its
own record. `fields` holds the fields that are not null in the event, which for an
update are the fields that changed. `changedFields` comes as the Pub/Sub API gives
it, as a bitmap to decode with the event schema when the list of names is
needed.

`gap: true` marks a gap event (`GAP_CREATE`, `GAP_UPDATE`…, `GAP_OVERFLOW`), where
Salesforce could not produce the change itself and the event has no fields. A
consumer reads the record again through the REST API.

## Where the subscription resumes

| situation | the subscription starts from |
|---|---|
| first start, no saved position | `LATEST`: the changes made from then on |
| restart | `CUSTOM`, the replay id of the last event published, read from `replay.properties` |

The position file is read through Camel's properties component
(`camel.component.properties.location`, missing file ignored), and the default
`LATEST` is written in the route itself, so that a saved position always wins.
Salesforce keeps change events for 72 hours, so an integration stopped longer
cannot resume after its position; `fallbackToLatestReplayId` would resume from
the latest, accepting the loss.

## Error handling

| what happens | what the integration does |
|---|---|
| Kafka unreachable | the publication is retried for as long as it takes, delay doubling up to `kafka.max-redelivery-delay`; the position does not move, nothing is lost |
| an event that cannot be read (no `ChangeEventHeader`) | sent as it came to `kafka.error-topic`, with `x-rejection-reason` |
| the position cannot be written | logged `position.not_written`; the next event writes it again |

## What was tested, and what was not

Salesforce itself could not be reached from the test environment. The tests ran
against WireMock and the local broker and covered the OAuth client credentials login, the
mapping of update, create (two records), gap and malformed events, the
publication per object, the position written then read back at restart
(`CUSTOM` and the replay id), and Kafka paused then released with the event
published once and the position moved only then. The gRPC
subscription of the Pub/Sub API was not tested, nor was the exact JSON Salesforce sends — the
sample events follow the CDC documentation. Test against a Developer Edition
org, with CDC enabled on the objects, before production.

## Deploying on RMIA Platform

See [How to use](How-to-use). Mount a persistent volume at
`salesforce.position-dir`, and run a single replica. Two subscriptions would
publish every change twice.
