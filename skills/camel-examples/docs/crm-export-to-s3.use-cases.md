# Enterprise use cases of Nightly CRM Export to S3

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template copies the whole content of a SaaS application, page by page, into the company's own storage, as complete files only.

## CRM contacts to the data lake (any industry)

Analysts join CRM data with sales and support data in the data lake. The CRM offers a paginated API, no export to the company's storage.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | CRM REST API | SaaS | HTTPS, JSON, paginated, bearer token |
| Target | Data lake bucket, read by Athena, Spark or Trino | AWS S3 | S3 API |

- **Adapt** — the page parameters of the CRM (`page`/`size`, `offset`/`limit`, or a cursor), the fields kept in `page-to-lines.jsonata`.
- **Why this template** — a night when the CRM fails produces no file rather than a partial one that the reports would take for complete.

## Backup of a SaaS application's data (regulated industries)

Regulators and the company's own policy require a copy of customer records outside the SaaS vendor, kept for years.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | SaaS API (CRM, helpdesk, HR system) | SaaS | HTTPS, JSON |
| Target | Archive bucket with object lock | S3-compatible storage, on-premise or European provider | S3 API |

- **Adapt** — `s3.override-endpoint` and path style for the on-premise store; one integration per object type exported.

## Daily product catalogue extract for partners (retail)

Marketplaces and affiliates fetch the catalogue every morning from a bucket the retailer shares with them.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Product information management API | SaaS | HTTPS, JSON |
| Target | Shared bucket | S3 | S3 API, read access for partners |

- **Adapt** — `export.cron` to 05:00, the key without time so that partners always read the same file of the day.

## When it does not fit

- With millions of records, write each page as part of a multipart upload rather than holding the export in memory.
- When only the changes are wanted, make an incremental export on a modification date, as `contacts-db-to-crm` reads its source.
