# Enterprise use cases of ERP Accounts to Salesforce, Bulk API 2.0

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template keeps large volumes of reference data in Salesforce in step with
the system that owns them.

## Customer accounts from the ERP (manufacturing, distribution)

The ERP owns customers, with their legal name, VAT number, billing address and credit status.
Sales must see the same in Salesforce, for 80,000 accounts.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | ERP database (PostgreSQL, or a replica of the ERP's database) | On-premise, reached through a private link | JDBC |
| Target | Salesforce Sales Cloud, Account by `ERP_Id__c` | SaaS | Bulk API 2.0, OAuth client credentials |

- **Adapt** — the query to the ERP's tables or a view prepared by the ERP team;
  the field list to the Salesforce fields.
- **Why this template** — 80,000 accounts take one job instead of 80,000 API
  calls; an account Salesforce refuses is listed with its reason.

## Products and price books (consumer goods, industrial equipment)

Sales quotes in Salesforce need the products and prices of the ERP, updated
every night.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | ERP or PIM | On-premise | JDBC |
| Target | Salesforce `Product2`, then `PricebookEntry` | SaaS | Bulk API 2.0 |

- **Adapt** — `salesforce.object` to `Product2` with its external id; a second
  integration for the price book entries, which reference the products.

## Contracts and installed base (utilities, equipment rental)

Field and service teams in Salesforce need the installed equipment and the
contracts managed in a billing system.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Billing system database | On-premise, legacy | JDBC |
| Target | Salesforce `Asset`, custom `Contract__c` | SaaS | Bulk API 2.0 |

- **Adapt** — one integration per object, scheduled in the order of their
  references.

## When it does not fit

- For a few changes that must arrive within seconds, call the REST API per record
  (`upsertSObject`), or `composite` for small groups.
- When changes go from Salesforce to other systems, see `salesforce-cdc-to-kafka`.
