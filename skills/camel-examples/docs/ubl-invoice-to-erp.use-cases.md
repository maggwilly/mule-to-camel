# Enterprise use cases of UBL E-Invoices to the ERP

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template takes in structured supplier invoices and books them, which
e-invoicing mandates make an everyday flow in Europe.

## Supplier invoices under the French e-invoicing reform (any company in France)

From September 2026, companies in France receive their supplier invoices
electronically, through a certified platform (plateforme agréée), in UBL,
CII or Factur-X. Accounts payable wants them in the ERP without retyping.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Sender | Certified e-invoicing platform | SaaS | HTTPS, UBL 2.1, OAuth 2 or mutual TLS |
| Target | ERP accounts payable (Sage, Cegid, SAP Business One, Odoo…) | On-premise or SaaS | HTTPS, JSON |

- **Adapt** — the ERP endpoint and the JSON of the stylesheet; the French
  extension (CIUS) checks with its Schematron.
- **Why this template** — an invoice the platform delivers twice is booked once;
  an ERP in its closing window answers 503 and the platform delivers again.

## Peppol invoices for the public sector (public administration, suppliers of the state)

Belgian, Dutch, Nordic and many other public buyers receive Peppol BIS Billing
3.0 invoices through their access point.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Sender | Peppol access point | SaaS | AS4 on the Peppol network, then HTTPS to the integration |
| Target | Financial management system | On-premise, often legacy | HTTPS through a private link |

- **Adapt** — the full Peppol Schematron for the business rules; the buyer
  reference (`BuyerReference`) used to route the invoice to the right budget.

## Freight invoices from carriers (logistics, manufacturing)

Carriers bill each shipment; hundreds of small invoices a day, checked against
the transport orders.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Sender | Carriers' billing systems, through an e-invoicing network | SaaS | HTTPS, UBL 2.1 |
| Target | Freight audit module of the TMS | Cloud | HTTPS, JSON |

- **Adapt** — the order reference mapped to the shipment id; a rule in XPath
  that refuses an invoice without it.

## When it does not fit

- When invoices arrive as PDF only, an OCR or capture service comes first.
- For documents that are orders or despatch advices, see `xml-content-router`.
