# Enterprise use cases of Snowflake Scores to Salesforce (Reverse ETL)

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template brings what the data team computes back to the people who act on it,
in the tool they use.

## Churn risk and lifetime value on the accounts (SaaS, telecom, insurance)

Data scientists score every customer each night; account managers should see the
score on the account and call the ones at risk.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Snowflake `CUSTOMER_SCORES`, written by the scoring pipeline | SaaS | JDBC, key-pair authentication |
| Target | Salesforce Account | SaaS | Bulk API 2.0, OAuth client credentials |

- **Adapt** — the fields to the scores of the data team; `sync.cron` after the
  scoring job.
- **Why this template** — tens of thousands of accounts in one job; a score
  Salesforce refuses is listed next to the data, for the data team to see.

## Product usage for customer success (B2B software)

Product usage is aggregated in Snowflake as active users, features used and last
login. Customer success managers need it on the account.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Snowflake view over the product events | SaaS | JDBC |
| Target | Salesforce Account or a custom object | SaaS | Bulk API 2.0 |

- **Adapt** — the scores table replaced by a view; a custom object for the usage
  history.

## Marketing segments (retail, consumer brands)

Segments computed in the warehouse drive campaigns run from Salesforce Marketing
Cloud or Sales Cloud lists.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Snowflake `SEGMENTS` | SaaS | JDBC |
| Target | Salesforce Contact or Lead | SaaS | Bulk API 2.0 |

- **Adapt** — `salesforce.object` to `Contact`, the external id to the customer
  id kept on the contact.

## When it does not fit

- When the target is the ERP or another database, a SQL route writes there directly.
- If scores must reach Salesforce within seconds, publish them on Kafka and call the
  REST API per record.
