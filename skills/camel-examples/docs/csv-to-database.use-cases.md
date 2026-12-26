# Enterprise use cases of CSV Files to PostgreSQL

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template loads files exported by systems that only know how to export files, and keeps the lines it cannot load instead of stopping on them.

## Supplier price lists (wholesale)

Suppliers send their price list each month as a CSV file. Purchasing needs it in the pricing database, and wants to know which lines were wrong rather than lose the whole list.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | CSV dropped on a shared volume by the file transfer service | On-premise | files |
| Target | Pricing database | Managed PostgreSQL | JDBC |

- **Adapt** — the JSONata mapping to the supplier's columns, the table in the migration, the volume at `csv.input.dir`.
- **Why this template** — a line with a bad price goes to the rejected file with its reason; the others are loaded.

## Payroll exports to the HR data warehouse (human resources)

The payroll software, installed on a server of the HR department, exports headcount and salary lines every night as CSV.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Payroll software export | On-premise, legacy | files, written by a scheduled job |
| Target | HR reporting database | PostgreSQL in the cloud | JDBC, TLS |

- **Adapt** — the mapping of the payroll codes, `?sslmode=require` in the JDBC URL; access to the volume restricted, since the data is personal.

## Meter readings from field devices (utilities)

A collection system writes one CSV per substation each hour with the readings of its meters.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Meter data collection | On-premise, operational network | files over a mounted share |
| Target | Readings database | PostgreSQL | JDBC |

- **Adapt** — the typing of timestamps and units in the mapping, a shorter `csv.poll.delay`.

## When it does not fit

- For files that are in an S3 bucket and must be refused whole when one line is wrong, see `partner-files-s3`.
- If the files are on a remote SFTP server, fetch them with `sftp-to-sftp`, or change the consumer of this template to `sftp:`.
