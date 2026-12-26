# Enterprise use cases of REST Facade over a Legacy SOAP Service

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template lets new applications use a legacy service without learning SOAP, and keeps that service's faults from reaching them as XML.

## Policy holder lookup over a mainframe service (insurance)

The policy administration system runs on a mainframe; its services are exposed as SOAP web services by an ESB. The new customer portal and the claims app need policy holder data in JSON.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Customer portal, claims app | Cloud | HTTPS, JSON |
| Legacy | Mainframe service through the ESB | On-premise, legacy | SOAP 1.1 over HTTPS, WS-Security username token |

- **Adapt** — the envelope to the WSDL operation, the security header, the XSLT to the fields the portal needs; the ESB reached through a private link.
- **Why this template** — a SOAP fault becomes 404 or 502 with a readable message; the portal team never parses XML.

## Account balance from a core banking system (banking)

The core banking system offers SOAP services designed twenty years ago. A mobile feature needs an account's balance.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Mobile back end | Cloud | HTTPS, JSON |
| Legacy | Core banking SOAP service | On-premise, legacy | SOAP over HTTPS, mutual TLS |

- **Adapt** — the client certificate as a stored configuration; `soap.timeout` short, so that the app shows an error rather than waiting.

## Tax and customs services (public sector, trade)

Administrations still publish many services in SOAP, among them VAT number checks and customs declarations status.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | ERP or order flow | SaaS or on-premise | HTTPS, JSON |
| Legacy | Public administration SOAP service | Public endpoint | SOAP over HTTPS |

- **Adapt** — the envelope and the fault mapping to the service's codes; cache the answer, since the service is rate-limited.

## When it does not fit

- If the service changes data and must not lose a request, put the request on Kafka first, then call the service as `kafka-to-https` does.
- For a service that is REST already, see `rest-to-https`.
