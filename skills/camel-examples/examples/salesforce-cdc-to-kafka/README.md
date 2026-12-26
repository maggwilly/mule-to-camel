# salesforce-cdc-to-kafka

Subscribes to the Change Data Capture events of Salesforce through the Pub/Sub
API and publishes one record per changed Salesforce record to the Kafka topic of
its object, keyed by the record id; the replay id of the last event published is
kept on a volume, so that a restart resumes after it.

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

| property | default | what it is |
|---|---|---|
| `camel.component.salesforce.login-url` / `SF_CLIENT_ID` / `SF_CLIENT_SECRET` | My Domain URL | connected app, OAuth client credentials |
| `salesforce.channel` | `/data/ChangeEvents` | CDC channel subscribed to |
| `salesforce.position-dir` | `/deployments/data/salesforce` | where the replay id is kept, on a persistent volume |

The full documentation is in the wiki of this repository, on the pages Home,
How to use and Enterprise use cases.
