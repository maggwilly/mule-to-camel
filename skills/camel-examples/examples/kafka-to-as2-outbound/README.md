# kafka-to-as2-outbound

Sends the interchanges of a Kafka topic to a trading partner over AS2, signed
and encrypted, and checks the signed MDN the partner answers with; a refusal is
parked at once, a partner that cannot be reached is tried again, then the
interchange is parked.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/beans.camel.yaml` | beans: `as2PrivateKey`, `as2CertificateChain`, `partnerCertificateChain` |
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: The delivery handles none of its errors, so that the consuming route decides between parking and retrying. |
| `routes/configuration-outbound-failures.camel.yaml` | error handling `outbound-failures`: A negative MDN is parked at once, since sending the same message again would get the same answer; a partner that cannot be reached, or answers with... |
| `routes/route-park-interchange.camel.yaml` | route `park-interchange`: Puts an interchange that could not be delivered on the parked topic, as it was, with the reason, for someone to look at and send again. |
| `routes/route-send-as2.camel.yaml` | route `send-as2`: One AS2 delivery, signed with our key and encrypted for the partner, asking for a signed MDN; the disposition of the MDN decides whether the delive... |
| `routes/route-send-to-partner.camel.yaml` | route `send-to-partner`: Sends each interchange of the outbound topic to the trading partner over AS2, signed and encrypted, and checks the signed MDN it answers with; a pa... |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `partner.host` / `partner.port` / `partner.as2-id` | `as2.partnera.example` / `4080` / `PartnerA_OID` | the partner AS2 endpoint |
| `as2.own-id` | `CAMELX_OID` | our AS2 id |
| `kafka.topic.outbound` / `kafka.topic.parked` | `edi.outbound.partnera` / `…parked` | topics |

The full documentation is in the wiki of this repository, on the pages Home,
How to use and Enterprise use cases.
