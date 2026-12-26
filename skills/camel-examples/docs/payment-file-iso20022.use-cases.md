# Enterprise use cases of SEPA Payment File (ISO 20022 pain.001)

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template turns payments decided in the company's systems into the file a bank
executes, checked before it leaves.

## Supplier payment runs (any company paying suppliers)

Accounts payable approves invoices for payment in the ERP or a spend management
tool; twice a week the payments must leave for the bank.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Approved payments from the ERP or the AP tool | On-premise or SaaS, through Kafka | Kafka, JSON |
| Bank | Corporate bank's file channel | Bank | SFTP, pain.001.001.09 |

- **Adapt** — the debtor account per company of the group; `batch.window-ms`
  to the payment run; the bank's implementation guide.
- **Why this template** — an IBAN typed wrong is stopped before the bank, and a
  file the bank would refuse is never sent.

## Refunds and claim payments (insurance, e-commerce)

Claims and returns produce many small payments to customers every day.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Claims system, returns service | Cloud | Kafka |
| Bank | Payment bank | Bank | SFTP, or EBICS through a gateway |

- **Adapt** — `batch.max-payments` to the bank's limit per file; the remittance
  information to the claim number.

## Payroll transfers (human resources, payroll bureaus)

The payroll engine produces the net pay of each employee for the pay date.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Source | Payroll engine | On-premise, often legacy | Kafka, or a file loaded into Kafka |
| Bank | Payroll account bank | Bank | SFTP or EBICS |

- **Adapt** — the category purpose `SALA` in `PmtTpInf`; access to the topics
  restricted, since salaries are personal data.

## When it does not fit

- If the bank only takes EBICS, put an EBICS client between the integration and the
  bank, or deliver to the EBICS gateway's directory.
- Instant payments one by one (SCT Inst) go through the bank's API, which this template does not call.
