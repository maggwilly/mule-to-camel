# kafka-to-https

Consumes a Kafka topic and sends each record to a service over HTTPS. A refusal
from the service is parked at once on a dead letter topic; a failure is retried
with an exponential back-off first.

```
kafka {{kafka.topic}} ──▶ direct:deliver-order ──▶ POST {{target.api.url}}
  2xx            → delivered
  4xx            → parked on {{kafka.dead-letter-topic}} at once      (header x-parking-reason)
  5xx, network   → retried 3 times, 2 s · 4 s · 8 s, then parked     (header x-parking-reason)
```

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-delivery-failures.camel.yaml` | error handling `delivery-failures`: A record whose delivery keeps failing is retried with an exponential back-off, then parked on the dead letter topic, so that it does not hold back ... |
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: A delivery attempt handles none of its errors, so that the calling route sees them and retries the attempt as a whole. |
| `routes/route-deliver-order.camel.yaml` | route `deliver-order`: One delivery attempt. |
| `routes/route-kafka-to-https.camel.yaml` | route `kafka-to-https`: Sends every record of the topic to the target service over HTTPS. |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `kafka.brokers` | `localhost:9092` | bootstrap servers |
| `kafka.topic` | `orders.created` | topic consumed |
| `kafka.group-id` | `orders-to-https` | consumer group |
| `kafka.dead-letter-topic` | `orders.created.dlq` | where undeliverable records are parked |
| `target.api.url` | `https://jsonplaceholder.typicode.com/posts` | service the records are posted to |

Build with `mvn package`, run with `java -jar target/quarkus-app/quarkus-run.jar`.

The full documentation — why the delivery is a route of its own, what a parked
record carries, testing with Nisshi — is in the wiki of this repository.
