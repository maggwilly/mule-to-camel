# Enterprise use cases of Customer Database to CRM Sync

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template keeps a SaaS CRM in step with the database that is the reference for customers, at the pace the CRM API allows.

## Customers of a billing system to the CRM (energy, telecom)

The billing system holds every customer and contract; sales and service work in a SaaS CRM that must show the same addresses, phones and contract status.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Billing database | On-premise, legacy application | JDBC (PostgreSQL), through a private link |
| CRM | Salesforce, HubSpot or Dynamics 365 | SaaS | HTTPS, REST, upsert by external id |

- **Adapt** — the query to the billing tables, the mapping to the CRM fields, the external id field created in the CRM.
- **Why this template** — a customer the CRM refuses lands in `sync_errors` with the reason; the night's other changes still reach the CRM.

## Members of an association or a mutual (non-profit, insurance)

The membership management application is the reference for members; the CRM is used for campaigns and member service.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Membership database | Hosted application, PostgreSQL | JDBC |
| CRM | CRM | SaaS | HTTPS, REST |

- **Adapt** — `sync.period` to an hour; the mapping of membership status to a CRM field.

## Accounts of a B2B e-commerce platform (wholesale)

Professional customers register on the e-commerce platform; account managers need them in the CRM.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | E-commerce database | Cloud, managed PostgreSQL | JDBC, TLS |
| CRM | CRM | SaaS | HTTPS, REST |

- **Adapt** — accounts and contacts as two objects of the CRM, with a second upsert route for the account.

## When it does not fit

- If the changes must reach the CRM within seconds, capture them with `cdc-postgres-to-kafka`, then deliver with `kafka-to-https`.
- The CRM must also write back to the database. A two-way sync needs conflict rules this template does not have.
