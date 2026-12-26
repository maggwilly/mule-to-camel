# SEPA credit transfer file in ISO 20022 pain.001.001.09 with an IBAN check, aggregation, xj and XSLT, and an XSD check before SFTP

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

Payments approved in the company's systems must reach the bank as a credit
transfer file. Banks in the SEPA area take ISO 20022 pain.001, usually by SFTP
or EBICS. The integration checks each payment, gathers them into one file per
execution date, writes the file, checks it against the official schema, and puts
it on the bank's server; a file the bank would refuse is never sent.

`kafka:payments.approved` → JSONata `mapping/payment.jsonata` (IBAN check
digits, BIC, EUR, amount, date) → `aggregate` per execution date → `xj` with
`xslt/batch-to-pain001.xsl` (JSON to pain.001) → `validator` with
`pain.001.001.09.xsd` → `sftp`, written as `.part` then renamed.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: Delivering the file handles none of its errors, so that the batch route retries the delivery and keeps the file when it cannot. |
| `routes/configuration-file-failures.camel.yaml` | error handling `file-failures`: A file the schema refuses is never sent, its batch goes to the rejected batches topic; a bank server that cannot be reached is retried, then the co... |
| `routes/route-batch-payments.camel.yaml` | route `batch-payments`: Gathers the payments of one execution date until the batch is full or its window ends, writes the pain.001 file, checks it against the ISO 20022 sc... |
| `routes/route-collect-payments.camel.yaml` | route `collect-payments`: Takes the approved payments, checks each one, IBAN check digits included, and gathers the valid ones into one batch per execution date; an invalid ... |
| `routes/route-deliver-to-bank.camel.yaml` | route `deliver-to-bank`: Writes the payment file on the bank's SFTP server under a temporary name, renamed once complete, so that the bank never reads half a file. |
| `mapping/payment.jsonata` | JSONata mapping |
| `xslt/batch-to-pain001.xsl` | XSLT stylesheet |
| `xsd/pain.001.001.09.xsd` | XML Schema the documents are validated against |
| `application.properties` | configuration, every value overridable per environment |

## Error handling

| what happens | what the integration does |
|---|---|
| an IBAN whose check digits are wrong (mod 97), a BIC of the wrong form, a currency other than EUR, an amount of zero or less, a date not `YYYY-MM-DD` | the payment goes to `kafka.topic.rejected` as received, with `x-rejection-reason`; the others are batched |
| the file does not pass the pain.001.001.09 schema (a name over 140 characters…) | nothing is sent; the batch goes to `kafka.topic.rejected-batches` with the schema errors |
| the bank's server cannot be reached | retried `bank.max-redeliveries` times, then the complete file goes to `kafka.topic.undelivered`, its name in `x-file-name`, to be sent again |
| a file of that name exists on the server | not overwritten (`fileExist: Fail`), so the delivery fails rather than replace a file the bank may be reading |

The tests covered five payments, two of them refused (an IBAN with a wrong check digit, a
payment in USD), two files written for two execution dates; a creditor name of
190 characters refused by the schema; the SFTP server stopped, four attempts,
the file kept whole in the undelivered topic.

## The file

```xml
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.09">
  <CstmrCdtTrfInitn>
    <GrpHdr><MsgId>P20261127023252215</MsgId><CreDtTm>2026-11-27T02:32:52</CreDtTm><NbOfTxs>2</NbOfTxs><CtrlSum>2015.50</CtrlSum>…</GrpHdr>
    <PmtInf><PmtMtd>TRF</PmtMtd><PmtTpInf><SvcLvl><Cd>SEPA</Cd></SvcLvl></PmtTpInf><ReqdExctnDt><Dt>2026-11-30</Dt></ReqdExctnDt>…
      <CdtTrfTxInf><PmtId><InstrId>PAY-1001</InstrId><EndToEndId>PAY-1001</EndToEndId></PmtId><Amt><InstdAmt Ccy="EUR">1770.00</InstdAmt></Amt>…</CdtTrfTxInf>
```

`xj` turns the batch JSON into its own XML form — every node an element with
`xj:name` and `xj:type` attributes — and runs the stylesheet on it in the same
step; the stylesheet selects on `@xj:name`, not on element names.

The schema in `xsd/` is `pain.001.001.09.xsd` as published on iso20022.org. A
bank's own rules (EPC implementation guidelines, a national profile, its
character set) go further; check the bank's guide, and test with its test
platform before the first real file.

## Things worth knowing

- Batches are held in memory until their window ends, so a restart within a window
  loses them, although their payments were read from Kafka. Give the `aggregate`
  a persistent `aggregationRepository` (JDBC), or keep the window short.
- Writing as `.part` then renaming matters, because a bank that picks up any file in the
  directory would otherwise read half a file.
- A signed file (XAdES, or EBICS) is not done here; the `xmlsecurity` component
  signs XML.

## Deploying on RMIA Platform

See [How to use](How-to-use). Run a single replica, since two would build two files
for the same execution date.
