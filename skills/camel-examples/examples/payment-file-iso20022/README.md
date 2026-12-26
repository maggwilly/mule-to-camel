# payment-file-iso20022

Gathers approved payments from Kafka into one SEPA credit transfer file per
execution date, in ISO 20022 pain.001.001.09, checked against the official
schema, and delivers it to the bank's SFTP server.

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

| property | default | what it is |
|---|---|---|
| `debtor.name` / `debtor.iban` / `debtor.bic` | — | the company account the transfers are paid from |
| `batch.max-payments` / `batch.window-ms` | `500` / `300000` | when a file is written |
| `bank.host` / `bank.username` / `BANK_SFTP_PASSWORD` | `sftp.bank.example` / `firefly` | the bank's SFTP server |

The full documentation is in the wiki of this repository, on the pages Home,
How to use and Enterprise use cases.
