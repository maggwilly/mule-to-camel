# Enterprise use cases of Salesforce Change Data Capture to Kafka

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template makes Salesforce a source of events for the rest of the company,
without polling its API.

## Customer master data for the ERP and the data platform (B2B, manufacturing)

Sales maintains accounts and contacts in Salesforce. The ERP, the billing system
and the data warehouse need each change within seconds.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Salesforce Sales Cloud, CDC on Account and Contact | SaaS | Pub/Sub API, gRPC, OAuth client credentials |
| Target | Kafka `salesforce.Account`, `salesforce.Contact` | Company cluster | Kafka |

- **Adapt** — a custom channel with the objects and a filter on the fields that
  matter, to stay within the CDC allocations.
- **Why this template** — a restart resumes after the last change published;
  an outage of Kafka holds the subscription instead of losing changes.

## Opportunities won to the quote-to-cash process (software, services)

A won opportunity starts provisioning, billing and onboarding.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Salesforce, CDC on Opportunity | SaaS | Pub/Sub API |
| Target | Kafka `salesforce.Opportunity`, read by `deal-won-to-erp`-style flows | Cloud | Kafka |

- **Adapt** — consumers filter on `fields.StageName`; gap events trigger a read
  of the opportunity through the REST API.

## Service cases to the field service and the on-premise ticketing (utilities)

Cases opened in Service Cloud must reach the dispatch system that runs on
premise.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Salesforce Service Cloud, CDC on Case | SaaS | Pub/Sub API |
| Target | Kafka, read by the dispatch connector | On-premise cluster, reached through a private link | Kafka |

- **Adapt** — outbound access to `api.pubsub.salesforce.com:7443` from the
  environment; the topic retention to the dispatch system's maintenance windows.

## When it does not fit

- To push changes to Salesforce instead of reading them from it, see
  `erp-to-salesforce-bulk-upsert`.
- When the objects are not enabled for CDC, or the edition has no CDC, poll with a
  SOQL query on `LastModifiedDate`, as `timer-http-to-kafka` polls a source.
