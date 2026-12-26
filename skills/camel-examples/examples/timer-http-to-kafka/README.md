# timer-http-to-kafka

Every minute, reads a source system over HTTPS, logs the answer, splits it into
items and publishes each item once to the Kafka topic of its state. A poll that
keeps failing ends on an error topic.

```
timer (60 s) ──▶ GET {{source.api.url}} ──▶ log
             ──▶ split $[*] ──▶ idempotentConsumer $.id      published once
                            ──▶ choice $.completed  → {{kafka.topic.completed}} | {{kafka.topic.open}}
errorHandler: deadLetterChannel → {{kafka.error-topic}}, 3 retries, exponential back-off
```

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/beans.camel.yaml` | beans: `publishedTodos` |
| `routes/configuration-poll-failures.camel.yaml` | error handling `poll-failures`: A poll that keeps failing, or an item that cannot be published, ends on the error topic with what was being done, after retries with an exponential... |
| `routes/route-poll-and-publish.camel.yaml` | route `poll-and-publish`: Every minute, reads the source system over HTTPS, logs what it answered, and publishes each item it has not published yet to the topic of its state. |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `source.api.url` | `https://jsonplaceholder.typicode.com/todos?_limit=10` | what is polled; must answer a JSON array |
| `poll.period` | `60000` | ms between polls |
| `kafka.brokers` | `localhost:9092` | bootstrap servers |
| `kafka.topic.completed` / `kafka.topic.open` | `todos.completed` / `todos.open` | where items go by state |
| `kafka.error-topic` | `todos.errors` | where failed polls go |

Build with `mvn package`, run with `java -jar target/quarkus-app/quarkus-run.jar`.

The full documentation — the dead letter channel, idempotency and its limits,
testing with Nisshi — is in the wiki of this repository.
