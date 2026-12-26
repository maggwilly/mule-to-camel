# Enterprise use cases of Partner Files from S3, per Warehouse

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template takes files dropped by many partners in one bucket, refuses a wrong file whole, and turns the rest into one summary per key — here per warehouse.

## Stock movements from third-party logistics providers (retail)

A retailer works with several 3PLs. Each drops a CSV of stock movements in the retailer's bucket every few minutes. Replenishment wants one net movement per warehouse and article, not dozens of files.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Drop bucket, one prefix per 3PL | AWS S3 | S3 API, an access key per partner |
| Target | Results bucket, read by the replenishment engine | AWS S3 | S3 API |

- **Adapt** — the column names in `movements.jsonata`; a bucket policy that lets each partner write only its prefix.
- **Why this template** — a 3PL's file with a bad quantity is quarantined whole, so stock is never half-updated from it.

## Sales from franchise stores (restaurants, franchises)

Each franchise's point-of-sale system exports its sales of the day to an S3-compatible bucket of the franchisor, hosted at a European provider.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Point-of-sale exports | Store, SaaS POS | files to S3-compatible storage |
| Target | Results bucket, read by finance | OVHcloud or Scaleway object storage | S3 API, path style |

- **Adapt** — `s3.override-endpoint`, `s3.endpoint`, `s3.force-path-style`; the aggregation key changed from warehouse to store.

## Readings from agricultural sensors (agriculture, IoT)

Sensor gateways upload batches of readings as CSV; agronomists want one summary per field each hour.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Gateway uploads | Field, cellular network | HTTPS upload to S3 |
| Target | Summaries bucket | S3 | S3 API |

- **Adapt** — `aggregate.window-ms` to an hour, the correlation on the field, a persistent aggregation repository since the window is long.

## When it does not fit

- To load each line on its own, with bad lines set aside, see `csv-to-database`.
- When the files must only be moved, see `sftp-to-sftp`.
