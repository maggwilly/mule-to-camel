# Streaming a large BMEcat XML catalogue to Kafka in constant memory with a StAX tokenizer, Jackson XML and JSONata

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

Suppliers send their catalogue as one XML file — BMEcat 2005 here, the format of
B2B catalogues in Europe — that can weigh gigabytes. Loading it whole would need
as much memory. The integration reads it as it streams, one `PRODUCT` element at
a time, turns each into a product event and publishes it, keyed by the
supplier's product id.

`file:` consumer → `split` streaming with `xtokenize` on `//b:PRODUCT` (StAX,
namespaces of the ancestors kept) → `jacksonXml` to a map → JSONata
`mapping/product.jsonata` → `kafka:{{kafka.topic}}`, key = `SUPPLIER_PID`.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: Publishing a product handles none of its errors, so that the feed route decides between the error topic and stopping the file. |
| `routes/configuration-feed-failures.camel.yaml` | error handling `feed-failures`: Kafka unreachable is retried, then stops the file, which is moved to .failed to be dropped again; products already published are published again th... |
| `routes/route-publish-product.camel.yaml` | route `publish-product`: Turns one BMEcat product into the product event of the catalogue and publishes it, keyed by the supplier's product id; a product that cannot be rea... |
| `routes/route-read-feed.camel.yaml` | route `read-feed`: Reads each catalogue file dropped in the input directory and splits it product by product as it streams, so that a file of any size is read in cons... |
| `mapping/product.jsonata` | JSONata mapping |
| `application.properties` | configuration, every value overridable per environment |

## Error handling

| what happens | what the integration does |
|---|---|
| a product without `SUPPLIER_PID`, or without a valid `net_list` price | the product goes to `kafka.error-topic` as XML, with `x-feed-file`, `x-feed-item` (its position) and `x-rejection-reason`; the file carries on |
| the file is cut or not well-formed | the products before the fault are published; the file moves to `.failed/` |
| Kafka unreachable | retried `kafka.max-redeliveries` times, then the file stops and moves to `.failed/` |
| the file is read to the end | it moves to `.done/<date>/` |

A file moved back from `.failed/` is read again from the start. Products
published already are published again, under the same key, and a compacted
topic keeps the last one.

### Why the bad product is caught in the route, not by onException

The split stops on the first failure when `stopOnException` is on — and that
includes a failure handled by `onException`. A bad product handled that way
ended the whole file after it, as the tests showed. The mapping is in a
`doTry` instead; only a Kafka failure, left unhandled, stops the file.

## Size and speed

In a test with 50,000 products (a 42 MB file) and the heap limited to 128 MB, the
file was read to the end with no memory error and the heap stayed below 25 MB. 10,000 products take about 50 s
against the local test broker, some 190 products per second.

`kafka.linger-ms` is 0 on purpose. Each product is sent and acknowledged before
the next; the Kafka 4 client waits 5 ms by default before a send, to batch it
with others, and that wait is spent on every product when there is nothing to
batch. 10,000 products took 180 s with it, 43 s without.

## Running it locally

```bash
docker run -d --name nisshi -p 9092:9092 ghcr.io/nisshi-io/nisshi:latest broker --listener-url tcp://0.0.0.0:9092 --advertised-listener-url tcp://localhost:9092 --storage-engine memory://nisshi/
for t in catalog.products catalog.products.rejected; do docker exec nisshi /nisshi topic create $t --partitions 1; done
mvn package
java -Xmx128m -Dfeed.input.dir=/tmp/feeds -Dfeed.read-lock-min-age=1s -jar target/quarkus-app/quarkus-run.jar
cp catalog.xml /tmp/feeds/
```

## Things worth knowing

- `readLock: changed` and `feed.read-lock-min-age` wait until a file has stopped
  growing, so that a supplier uploading a large file is not read half-way.
- Jackson reads repeated elements (two `PRODUCT_PRICE`) as a list and a single
  one as an object; the JSONata paths work with both. The text of an element that
  has attributes (`<INTERNATIONAL_PID type="gtin">`) is under the empty key,
  read with `$lookup($gtin, "")`.

## Deploying on RMIA Platform

See [How to use](How-to-use). Mount a volume for the input directory, shared
with the SFTP or the upload that receives the catalogues.
