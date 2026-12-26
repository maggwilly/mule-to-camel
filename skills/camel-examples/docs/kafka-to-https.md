# Kafka records delivered to an HTTPS service, with retries and a dead letter topic

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

Each record of a topic is posted to a service over HTTPS, in order. Whether the
service accepted the record, refused it for good or failed for now decides
what happens next. A record that cannot be delivered never blocks the ones behind
it, because it is parked on a dead letter topic, intact, with the reason.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-delivery-failures.camel.yaml` | error handling `delivery-failures`: A record whose delivery keeps failing is retried with an exponential back-off, then parked on the dead letter topic, so that it does not hold back ... |
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: A delivery attempt handles none of its errors, so that the calling route sees them and retries the attempt as a whole. |
| `routes/route-deliver-order.camel.yaml` | route `deliver-order`: One delivery attempt. |
| `routes/route-kafka-to-https.camel.yaml` | route `kafka-to-https`: Sends every record of the topic to the target service over HTTPS. |
| `application.properties` | configuration, every value overridable per environment |

## Error handling

| the service answers | why | what happens |
|---|---|---|
| 2xx | accepted | logged `order.delivered`, offset committed |
| 4xx | the order itself is refused; sending it again gets the same answer | parked at once, `x-parking-reason: refused by the target with HTTP 404` |
| 5xx | the service is failing now | retried 3 times (2 s, 4 s, 8 s), then parked, `x-parking-reason: target failed with HTTP 503` |
| nothing (unreachable, TLS, timeout) | network | same as 5xx, with the exception message as the reason |

A parked record is the record as it was consumed — same value — on
`{{kafka.dead-letter-topic}}`, with the `x-parking-reason` header. Replaying it
is producing it again to `{{kafka.topic}}` once the cause is fixed.

### Why the delivery is a route of its own

Camel retries **the step that failed**, not the whole route. The step that
fails on a 5xx is the `throwException`; retried on its own, it would fail again
without calling the service. Moving the call into `direct:deliver-order` makes
the failing step of the consuming route the `to: direct:deliver-order`, so each
retry is a full new attempt.

Two details make that work:

- the delivery route has `noErrorHandler` (through the
  `failures-go-to-the-caller` route configuration). With the default error
  handler, the exception would be marked as already handled there and the
  consuming route would never retry it;
- the delivery route starts by putting the original order back in the body,
  since a failed attempt leaves the service's error answer there.

## Configuration

| property | default | what it is |
|---|---|---|
| `kafka.brokers` | `localhost:9092` | bootstrap servers |
| `kafka.topic` | `orders.created` | topic consumed |
| `kafka.group-id` | `orders-to-https` | consumer group; offsets are kept per group |
| `kafka.dead-letter-topic` | `orders.created.dlq` | where undeliverable records go |
| `target.api.url` | `https://jsonplaceholder.typicode.com/posts` | URL the records are posted to |
| `delivery.max-redeliveries` | `3` | retries of a failed delivery |
| `delivery.redelivery-delay` | `2000` | first retry delay, doubled each time |
| `delivery.max-redelivery-delay` | `60000` | longest delay between two retries |

While a record is being retried, the partition waits, because records are delivered in
order. Keep `max-redeliveries × delay` well below the consumer's
`max.poll.interval.ms` (5 minutes by default).

## Running it locally, with Nisshi as the broker

```bash
docker run -d --name nisshi -p 9092:9092 ghcr.io/nisshi-io/nisshi:latest broker \
  --listener-url tcp://0.0.0.0:9092 --advertised-listener-url tcp://localhost:9092 \
  --storage-engine memory://nisshi/
docker exec nisshi /nisshi topic create orders.created --partitions 1
docker exec nisshi /nisshi topic create orders.created.dlq --partitions 1
echo '{"value": {"orderId":"SO-6001","customer":"Firefly","total":80.9}}' \
  | docker exec -i nisshi /nisshi cat produce orders.created

mvn package
java -jar target/quarkus-app/quarkus-run.jar                                                      # 201, delivered
java -Dtarget.api.url=https://jsonplaceholder.typicode.com/posts/1/missing -Dkafka.group-id=t2 \
     -jar target/quarkus-app/quarkus-run.jar                                                      # 404, parked at once
java -Dtarget.api.url=https://httpbin.org/status/503 -Dkafka.group-id=t3 -Ddelivery.redelivery-delay=300 \
     -jar target/quarkus-app/quarkus-run.jar                                                      # 503, retried, parked
```

A new `kafka.group-id` reads the topic again from the start. Read the dead
letter topic with its headers:

```bash
docker run --rm --network container:nisshi apache/kafka:3.9.0 \
  /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic orders.created.dlq --from-beginning --property print.headers=true --timeout-ms 8000
```

A consumer killed without leaving its group holds its partitions until its
session expires (45 s), and the next start of the same group waits that long before
it receives anything.

## Things worth knowing

- **Kafka headers are `CamelKafka*` in Camel 4**, namely `CamelKafkaKey`,
  `CamelKafkaPartition`, `CamelKafkaOffset`, `CamelKafkaTopic`.
- **Nothing from the record reaches the service as an HTTP header**, because
  `removeHeaders "*"` runs before the call.
- **`Accept-Encoding: gzip` is set on purpose.** Otherwise the HTTP client
  offers Brotli, which needs a native decoder the runtime may not have.

## Deploying on RMIA Platform

Create the integration from this template, set the brokers, topics and target
URL for each environment, and keep the target's credentials in Secret Manager.
A record on the dead letter topic is an order that was not delivered, so monitor that topic.
