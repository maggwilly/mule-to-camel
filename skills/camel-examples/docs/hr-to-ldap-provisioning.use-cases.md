# Enterprise use cases of HR Joiners, Movers and Leavers to LDAP

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template makes the HR system the source of who has an account, and closes the
gap between a departure and the removal of access.

## Accounts from the HR system of record (any company)

The HR information system (Workday, SAP SuccessFactors, Lucca, Personio…) knows
arrivals, changes and departures; IT creates and removes accounts by hand from
e-mails.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | HRIS events, published by its connector or webhooks | SaaS | Kafka `hr.events`, JSON |
| Directory | OpenLDAP or another LDAPv3 directory | On-premise | LDAPS |

- **Adapt** — `hr-event.jsonata` to the HR event format and the uid rule of the
  company; the groups given to a joiner by department.
- **Why this template** — a leaver leaves every group the moment the event
  arrives; nothing is deleted, the entry is kept for audits.

## Seasonal and contract workers (retail, logistics)

Hundreds of temporary workers arrive and leave each season; their accounts must
not outlive their contracts.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Staffing or HR system | SaaS | Kafka |
| Directory | Directory used by the warehouse and store applications | On-premise | LDAPS |

- **Adapt** — the leaver event sent on the contract end date; the parked topic
  watched by the identity team.

## Reorganisations (any company)

A reorganisation moves people between departments and managers in one go.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | HRIS mass update | SaaS | Kafka, one mover event per person |
| Directory | Company directory | On-premise | LDAPS |

- **Adapt** — consumers of the directory that depend on `manager` (approval
  workflows) see the change as soon as it is applied.

## When it does not fit

- A target that is a cloud identity provider is provisioned with SCIM, over HTTPS.
- Passwords must be set. An initial password is the identity system's job, not
  an LDIF written from HR data.
