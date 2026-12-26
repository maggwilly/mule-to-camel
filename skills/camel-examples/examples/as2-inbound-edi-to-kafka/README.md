# as2-inbound-edi-to-kafka

An AS2 server for the trading partners, which decrypts their EDIFACT interchanges,
checks their signature, answers with a signed MDN, and publishes each
interchange to the Kafka topic of its message type — once, even when the
partner sends it again.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/beans.camel.yaml` | beans: `receivedInterchanges`, `as2PrivateKey`, `as2CertificateChain`, `partnerCertificateChain` |
| `routes/configuration-interchange-failures.camel.yaml` | error handling `interchange-failures`: Kafka unreachable is retried, then the interchange is forgotten as received and the failure goes back to the AS2 server, so that the partner does n... |
| `routes/route-publish-interchange.camel.yaml` | route `publish-interchange`: Reads the EDIFACT envelope of the interchange, drops one received already, and publishes it to the topic of its message type, keyed by sender and i... |
| `routes/route-receive-as2-message.camel.yaml` | route `receive-as2-message`: Receives the AS2 messages of the trading partners, decrypted and checked against the partner's signature by the AS2 server, which answers with a si... |
| `mapping/edifact-envelope.jsonata` | JSONata mapping |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `as2.server-port` / `as2.request-uri` | `8090` / `/as2` | where the partners send |
| `as2.keystore` / `AS2_KEYSTORE_PASSWORD` | `/deployments/as2/as2.p12` | our key and the partner certificate |
| `edi.message-types` | `ORDERS,DESADV,INVOIC,ORDRSP` | types published, one topic each |

The full documentation is in the wiki of this repository, on the pages Home,
How to use and Enterprise use cases.
