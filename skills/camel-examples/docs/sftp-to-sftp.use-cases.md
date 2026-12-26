# Enterprise use cases of SFTP to SFTP File Transfer

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template replaces the scripts and scheduled tasks that move files between servers, with retries, host key checks and a place for the files that could not be moved.

## Bank statements to the treasury system (finance)

The bank puts the account statements of the day (CAMT.053, MT940) on its SFTP server. The treasury management system reads them from its own SFTP inbox.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Bank SFTP server | Bank | SFTP, key or password |
| Target | Treasury system inbox | On-premise | SFTP |

- **Adapt** — the two servers, the sorting by type (`.xml` CAMT, `.sta` MT940), the bank's host key in `known_hosts`.
- **Why this template** — the file is written under a temporary name and renamed, so the treasury system never reads half a statement.

## EDI files with a retail partner (retail, consumer goods)

A retailer exchanges EDIFACT orders and despatch advices with its suppliers through their SFTP servers.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Supplier SFTP outbox | Partner | SFTP |
| Target | EDI translator inbox | On-premise, legacy | SFTP |

- **Adapt** — one integration per partner; the directories per message type.

## Archive of production reports (manufacturing)

Each plant's MES writes quality reports to a local SFTP server; they must be copied to the central archive.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Plant SFTP server | On-premise, plant network | SFTP |
| Target | Central archive | Data centre | SFTP |

- **Adapt** — the plant network reached through a private link; `source.poll.delay` to the pace of the reports.

## When it does not fit

- If the target is a bucket, write with `aws2-s3` as `partner-files-s3` does.
- When the content must be checked or transformed, load it with `csv-to-database`, or add a mapping between the two endpoints.
