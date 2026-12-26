# Enterprise use cases of LDAP Directory Lookup API

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template gives applications one simple, safe way to ask the directory who
someone is.

## Approval workflows that need the manager (any company)

Purchase requests, holiday requests and access requests go to the requester's
manager. The workflow tool runs in the cloud; the directory is on premise.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Workflow or ITSM tool | SaaS | HTTPS, JSON, through the gateway |
| Directory | OpenLDAP or Active Directory | On-premise, reached through a private link | LDAPS |

- **Adapt** — the attributes to the directory schema (`sAMAccountName` and
  `memberOf` on Active Directory); the gateway policy that authenticates the
  workflow tool.
- **Why this template** — the directory is never exposed; a filter cannot be
  injected through the request.

## Profile data for an intranet or a mobile app (any company)

The intranet shows names, titles, phones and teams; the mobile app shows the
employee's own profile.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Intranet, mobile app back end | Cloud | HTTPS, JSON |
| Directory | Company directory | On-premise | LDAPS |

- **Adapt** — a cache at the gateway for repeated lookups; the fields returned
  limited to what the app shows.

## Access reviews (regulated industries)

Auditors review who belongs to which group, every quarter.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Caller | Access review tool | SaaS | HTTPS, JSON |
| Directory | Directory with the groups that grant access | On-premise | LDAPS |

- **Adapt** — a second route that lists a group's members, on the same model.

## When it does not fit

- To change the directory instead of reading it, see `hr-to-ldap-provisioning`.
- If the directory is a cloud identity provider (Entra ID, Okta), use its REST API,
  as `rest-to-https` does.
