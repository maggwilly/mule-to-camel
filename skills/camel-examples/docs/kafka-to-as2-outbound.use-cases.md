# Enterprise use cases of Documents to Partners over AS2

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template delivers what the company's systems produce to partners who require
AS2, with the proof of delivery their agreement asks for.

## Invoices to retailers (consumer goods)

Retailers require INVOIC messages over AS2, and dispute an invoice they cannot
prove they received.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Kafka `edi.outbound.<retailer>`, fed by the EDI translator from the ERP invoices | Company cluster | Kafka |
| Partner | Retailer AS2 server | Partner | AS2, signed MDN |

- **Adapt** — one deployment per retailer; the parked topic watched by the EDI team.
- **Why this template** — a negative MDN is parked with its reason at once; a
  retailer whose server is down still gets the invoice, later.

## Order responses and despatch advices to customers (wholesale, manufacturing)

Customers' procurement systems expect ORDRSP and DESADV over AS2.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Order management and WMS, through the EDI translator | Mixed | Kafka |
| Partner | Customer AS2 endpoint | Partner | AS2 |

- **Adapt** — `as2.content-type` to the format agreed (EDIFACT, X12, XML).

## Customs and regulatory filings (trade, pharmaceuticals)

Some authorities and their intermediaries take filings over AS2.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Filing system | On-premise | Kafka |
| Partner | Authority gateway | Public | AS2, signed and encrypted |

- **Adapt** — the authority's certificate and AS2 id; longer timeouts, since
  such gateways answer slowly.

## When it does not fit

- For a partner that receives over SFTP or an API, see `sftp-to-sftp` or `kafka-to-https`.
- If the partner only answers with asynchronous MDNs, an MDN receiver must be added.
