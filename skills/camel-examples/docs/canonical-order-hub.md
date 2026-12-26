# Canonical order model from several e-commerce platforms with one JSONata mapping per source, chosen at run time

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

A retailer sells through several shops — a Shopify store, a WooCommerce site, a
Magento 2 B2B portal — each sending its orders in its own format. The order
management, the warehouse and finance should know one order format, not three.
The hub maps each webhook to the canonical order with the mapping of its source,
checks the result against the canonical schema, and publishes it.

`POST /webhooks/orders/{source}` → source in `hub.sources`, otherwise 404 →
`toD jsonata:mapping/${source}.jsonata` → `json-validator` with
`schema/canonical-order.schema.json` → `kafka:{{kafka.topic}}`, key
`<source>:<order id>` → 202.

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

## Error handling

| what happens | the shop gets |
|---|---|
| a source not in `hub.sources` | 404 `source.unknown` |
| the mapped order does not follow the canonical schema (an e-mail address that is not one, no line…) | 422 `order.not_canonical` with the schema errors |
| Kafka cannot take the order within `kafka.max-block-ms` | 503 with `Retry-After: 60` |
| published | 202 with the canonical `orderId` |

Shops resend a webhook that failed, each in its own way. Shopify retries over
several hours, WooCommerce disables a webhook after five failures in a row. A 422 is a
mapping to fix, not a call to retry, so watch `order.not_canonical` in the logs.

The tests covered a Shopify, a WooCommerce and a Magento 2 order to the same canonical
form, an unknown source, a Shopify order with an invalid e-mail address, and
Kafka paused (503 after 10 s, then 202 once it was back).

## The mappings

| source | what the mapping handles |
|---|---|
| `shopify.jsonata` | prices as strings, shipping under `total_shipping_price_set.shop_money`, e-mail lower-cased |
| `woocommerce.jsonata` | `date_created_gmt` without zone, made UTC; item totals from `line_items.subtotal` |
| `magento.jsonata` | the child items of a configurable product (`parent_item_id`) left out, so that a product is not counted twice; address under `extension_attributes.shipping_assignments` |

To add a shop, write `mapping/<source>.jsonata`, add the name to `hub.sources`,
and give the shop the address `/webhooks/orders/<source>`.

## Things worth knowing

- `toD` builds one endpoint per mapping, kept and reused, so the mappings are
  compiled once for all orders.
- Shopify and WooCommerce sign their webhooks with an HMAC-SHA256 of the body
  (`X-Shopify-Hmac-Sha256`, `X-WC-Webhook-Signature`). The YAML DSL has no HMAC
  function, so check the signature at the gateway, or add a small processor.
- The canonical `orderId` is `<source>:<id>`, unique across shops; consumers use
  it to recognise an order sent twice.

## Deploying on RMIA Platform

See [How to use](How-to-use). Publish `/webhooks/orders/*` on a gateway in API
Manager.
