# Documents sent to trading partners over AS2, signed and encrypted, with the MDN disposition checked and refusals parked

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

Invoices, despatch advices and order responses must reach the partners over AS2,
the way their EDI agreement requires. The integration sends each interchange of
its topic to one partner, signed with our key and encrypted for the partner, asks
for a signed MDN, and decides from the MDN whether the delivery succeeded.

`kafka:{{kafka.topic.outbound}}` → `as2:client/send` (SIGNED_ENCRYPTED, SHA-256
with RSA, AES-128, signed MDN asked) → disposition read from the MDN → parked on
a refusal or after the retries.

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

## What happens

| the partner | the integration |
|---|---|
| answers MDN `processed` (or `processed/warning`) | delivered, logged with the disposition |
| answers a negative MDN (`processed/error: decryption-failed`, `authentication-failed`…) | parked at once with the disposition, since sending again would get the same answer |
| cannot be reached, times out, answers without MDN | tried again `partner.max-redeliveries` times with a doubling delay, then parked with the error |

The tests against OpenAS2 4.5.0 gave a DESADV delivered with a signed MDN `processed`;
a message encrypted for a certificate the partner has no key for, answered
`processed/Error:decryption-failed` and parked; OpenAS2 paused, four attempts,
then parked with the interchange and its key.

### Why the Disposition line is read as written

The AS2 component parses the MDN, but OpenAS2 writes its error modifier as
`processed/Error:decryption-failed`, without a space after the colon, and the
parser then reports `processed` with no modifier, so a refused message would have
been counted as delivered. The integration reads the `Disposition:` line of the
MDN as the partner wrote it, in a few lines of Groovy, and only `processed` or
`processed/warning` count as success, as RFC 4130 says.

## Things worth knowing

- There is one integration per partner. Its URL, AS2 id, certificate and topic are
  properties; a new partner is a new deployment of the same repository.
- The MDN is synchronous here. A partner that only answers asynchronously needs
  `receiptDeliveryOption` and an MDN receiver.
- A parked interchange is replayed by putting it back on the outbound topic.

## Deploying on RMIA Platform

See [How to use](How-to-use).
