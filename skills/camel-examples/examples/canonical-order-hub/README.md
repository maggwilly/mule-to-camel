# canonical-order-hub

Receives the order webhooks of Shopify, WooCommerce and Magento 2, maps each with
the JSONata mapping of its source to one canonical order, checks it against the
canonical JSON Schema, and publishes it to Kafka.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-kafka-unavailable.camel.yaml` | error handling `kafka-unavailable`: When Kafka cannot take the order, the shop is told to send the webhook again, which every shop platform does on its own for a while. |
| `routes/orders-webhooks-api.camel.yaml` | REST contract: POST /webhooks/orders/{source} |
| `routes/route-receive-order.camel.yaml` | route `receive-order`: Maps the order of any known shop to the canonical order with the mapping of its source, checks the result against the canonical schema, and publish... |
| `mapping/magento.jsonata` | JSONata mapping |
| `mapping/shopify.jsonata` | JSONata mapping |
| `mapping/woocommerce.jsonata` | JSONata mapping |
| `schema/canonical-order.schema.json` | JSON Schema the input is validated against |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `hub.sources` | `shopify,woocommerce,magento` | sources accepted, one mapping each |
| `kafka.topic` | `orders.canonical` | where canonical orders go |

The full documentation is in the wiki of this repository, on the pages Home,
How to use and Enterprise use cases.
