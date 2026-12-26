# large-xml-feed-to-kafka

Reads product catalogues in BMEcat 2005 XML, of any size, product by product as
the file streams, and publishes each product to Kafka in the format of the
catalogue; a product that cannot be read goes to an error topic, the others
carry on.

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

| property | default | what it is |
|---|---|---|
| `feed.input.dir` | `/deployments/data/feeds` | where the catalogues are dropped |
| `kafka.topic` / `kafka.error-topic` | `catalog.products` / `catalog.products.rejected` | topics |
| `kafka.linger-ms` | `0` | keep it at 0, because products are sent one by one |

The full documentation is in the wiki of this repository, on the pages Home,
How to use and Enterprise use cases.
