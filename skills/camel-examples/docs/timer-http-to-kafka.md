# Scheduled HTTPS poll published to Kafka, with a dead letter channel

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

A timer reads a source system over HTTPS every minute. Each item of the answer
is published to Kafka once, on the topic that matches its state, keyed by its
id. When the source cannot be read, the poll is retried, then reported on an
error topic.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/beans.camel.yaml` | beans: `publishedTodos` |
| `routes/configuration-poll-failures.camel.yaml` | error handling `poll-failures`: A poll that keeps failing, or an item that cannot be published, ends on the error topic with what was being done, after retries with an exponential... |
| `routes/route-poll-and-publish.camel.yaml` | route `poll-and-publish`: Every minute, reads the source system over HTTPS, logs what it answered, and publishes each item it has not published yet to the topic of its state. |
| `application.properties` | configuration, every value overridable per environment |

## Error handling

| what happens | what the route does | where to look |
|---|---|---|
| source answers 4xx/5xx | `HttpOperationFailedException`, retried 3 times with 2 s, 4 s, 8 s | `WARN … On delivery attempt: n` |
| still failing | the dead letter channel publishes the `poll.failed` event | topic `{{kafka.error-topic}}` |
| source unreachable | same as above | same |
| an item cannot be published | retried, then that item goes to the error topic; the other items carry on | same |
| an item was already published | skipped by the `idempotentConsumer` | nothing is published |

The body is set to a `poll.failed` event *before* the HTTP call on purpose, because a
dead letter channel sends the message as it is at the moment of failure, and a
timer message is otherwise empty.

## Idempotency, and its limit

`publishedTodos` is a `MemoryIdempotentRepository`, declared in the route file:

```yaml
- beans:
    - name: publishedTodos
      type: org.apache.camel.support.processor.idempotent.MemoryIdempotentRepository
```

It remembers the last 1000 ids **in memory**, so a restart forgets them and the
first poll after it republishes everything. When that matters, replace it with
a persistent repository (JDBC, Infinispan, Redis, Kafka) of the same interface.

## Configuration

| property | default | what it is |
|---|---|---|
| `source.api.url` | `https://jsonplaceholder.typicode.com/todos?_limit=10` | URL polled; must answer a JSON array of objects with `id` and `completed` |
| `poll.period` | `60000` | ms between polls |
| `poll.delay` | `5000` | ms before the first poll |
| `poll.max-redeliveries` | `3` | retries of a failed poll |
| `poll.redelivery-delay` | `2000` | first retry delay, doubled each time |
| `kafka.brokers` | `localhost:9092` | bootstrap servers |
| `kafka.topic.completed` | `todos.completed` | topic of completed items |
| `kafka.topic.open` | `todos.open` | topic of the others |
| `kafka.error-topic` | `todos.errors` | topic of failed polls |

To adapt it to your source, change `source.api.url`, the `$[*]` split, the
`$.id` key and the `$.completed` choice.

## Running it locally, with Nisshi as the broker

[Nisshi](https://docs.nisshi.io) is a Kafka-compatible broker; in memory, it
needs no setup.

```bash
docker run -d --name nisshi -p 9092:9092 ghcr.io/nisshi-io/nisshi:latest broker \
  --listener-url tcp://0.0.0.0:9092 --advertised-listener-url tcp://localhost:9092 \
  --storage-engine memory://nisshi/
for t in todos.completed todos.open todos.errors; do docker exec nisshi /nisshi topic create $t --partitions 1; done

mvn package
java -Dpoll.period=10000 -jar target/quarkus-app/quarkus-run.jar
```

Read what was published, with its keys:

```bash
docker run --rm --network container:nisshi apache/kafka:3.9.0 \
  /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic todos.completed --from-beginning --property print.key=true --timeout-ms 8000
```

`nisshi cat consume <topic>` shows the values too, but prints the key as `null`
even when it is set; use a standard consumer to check keys.

To see the error path, poll a URL that fails:

```bash
java -Dsource.api.url=https://httpbin.org/status/503 -Dpoll.redelivery-delay=300 -jar target/quarkus-app/quarkus-run.jar
```

## Things worth knowing

- **The key header is `CamelKafkaKey`.** Camel 4 renamed the Kafka headers;
  `kafka.KEY` is ignored silently and the record goes out without a key.
- **`Accept-Encoding: gzip` is set on purpose.** Otherwise the HTTP client
  offers Brotli, which needs a native decoder the runtime may not have.
- **No OGNL in expressions.** `${body.length()}` or `${header.a.b}` need
  the `bean` language, which is not in the build.
- **A Kafka outage loses nothing while the error topic is on the same broker.**
  When the broker was stopped in a test, the items of a poll could reach neither the
  topic nor the error topic, and they were published by a later poll once the
  broker was back. With an error topic on another broker that stays up, they
  would be dead-lettered instead, and would have to be replayed from there.

## Deploying on RMIA Platform

Create the integration from this template, set `kafka.brokers` and the topic
names for each environment, and keep broker credentials in Secret Manager.
