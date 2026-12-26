# AS2 inbound EDIFACT to Kafka with decryption, signature check, signed MDN and one topic per message type

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

Retailers, carriers and suppliers exchange EDI over AS2. Each message is signed
and encrypted, and the receiver proves it received it with a signed receipt, the
MDN. The integration is the AS2 server of the company. It decrypts what the
partners send, refuses what does not carry the partner's signature, reads the
EDIFACT envelope, and publishes the interchange to the topic of its message type.
The positive MDN only leaves once the interchange is on Kafka.

`as2:server/listen` (decryption with our key, signature checked against the
partner certificate, signed MDN) → JSONata `mapping/edifact-envelope.jsonata`
(UNB sender, recipient, control reference; UNH message type) → idempotent
consumer on *sender:control reference* → `kafka:edi.<type>`.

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

## What the partner gets

| the message | MDN | the integration |
|---|---|---|
| signed and encrypted, a known type (ORDERS, DESADV…) | `processed`, signed | published to `edi.<type>`, key `<sender>:<control reference>` |
| the same interchange again (same sender, same control reference) | `processed` | not published again |
| an EDIFACT type not in `edi.message-types` (PRICAT…) | `processed` | published to the unrouted topic |
| not EDIFACT (no UNB, no UNH) | `processed` | sent as received to the unreadable topic |
| signed with a key that is not the partner's | `processed/error: authentication-failed` | nothing published |
| Kafka cannot take it | none, HTTP 500 | the partner AS2 software sends again; published on the next attempt |

The MDN says the message was received intact, not that its content is
accepted. Business refusals travel back as EDIFACT CONTRL or APERAK messages,
produced by the systems that read the topics.

Tested against OpenAS2 4.5.0 as the partner, signing SHA-256 and encrypting
AES-128, with an ORDERS, a DESADV, the ORDERS again, a PRICAT, a text file, a message
signed with another key; then Kafka paused — HTTP 500, OpenAS2 put the message
in its resend queue, resent it once Kafka was back, and it was published and
acknowledged.

## Keys and certificates

The keystore holds our key with its certificate (`as2.key-alias`) and the
partner certificate (`as2.partner-alias`). The AS2 component takes them as
Java objects; `routes/beans.camel.yaml` reads them from the keystore with short
Groovy scripts. Certificates expire, so plan the renewal with each partner, who
must receive the new certificate before it is used.

## Things worth knowing

- The AS2 server opens a listener of its own, on `as2.server-port`, apart from
  the runtime port 8080, and the partners must reach that port.
- The partner software decides how often it resends after a failure; OpenAS2
  resends from its resend queue, `resend_max_retries` times.
- The memory of received interchanges is kept in memory, 10,000 entries. A
  restart forgets it, and consumers should use the key too.
- The interchange is published as the partner sent it. Reading the segments is
  for the consumers, with their EDI tooling.

## Deploying on RMIA Platform

See [How to use](How-to-use).
