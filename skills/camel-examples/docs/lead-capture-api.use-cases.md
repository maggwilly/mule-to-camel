# Enterprise use cases of CRM Lead Capture API

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template stands between the places leads come from and the CRM. It checks them, refuses those without consent, and keeps sales from getting duplicates of people they already know.

## Website and landing page forms (B2B software)

Marketing runs a website and campaign landing pages. Every form posts to one API; leads must land in the CRM within seconds, without duplicating existing contacts.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Website, landing page builder | SaaS | HTTPS, JSON |
| CRM | Salesforce, HubSpot or Dynamics 365 | SaaS | HTTPS, REST, OAuth 2 bearer token |

- **Adapt** — the paths of the CRM API, the mapping to the CRM's lead fields, the consent field to the one the forms send.
- **Why this template** — a CRM API limit reached during a campaign is retried; when the CRM stays unavailable the form gets 503 and sends again.

## Trade show badge scans (industrial equipment)

Sales staff scan visitors' badges with an app at trade shows. Thousands of scans arrive in a day, many of existing customers.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Badge scanning app | SaaS (event organiser) | HTTPS webhook, JSON |
| CRM | CRM of the company | SaaS | HTTPS, REST |

- **Adapt** — the schema to the scan payload; the source set to the event name in the mapping.

## Leads from partners and resellers (insurance, telecom)

Brokers and resellers send prospects through a partner portal. Consent must be proven for each, and the company must know which partner sent it.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Partner portal | Cloud | HTTPS, JSON, API key per partner at the gateway |
| CRM | CRM, or an on-premise CRM such as Dynamics on-premises | SaaS or on-premise | HTTPS, REST |

- **Adapt** — the partner id from the gateway into the lead; the consent date and text kept.

## When it does not fit

- For contacts that already exist in a database and must be kept in step, see `contacts-db-to-crm`.
- When the CRM must tell other systems about new leads, see `crm-webhook-to-kafka`.
