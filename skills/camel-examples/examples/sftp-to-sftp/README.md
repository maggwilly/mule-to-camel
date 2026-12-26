# sftp-to-sftp

Picks up the files dropped on a source SFTP server and writes them on a target
SFTP server, sorted into a directory by type, under a temporary name until the
upload is complete.

```
sftp source/{{source.directory}} ──▶ choice
   empty file      → not sent, logged
   *.csv           → target/{{target.directory}}/csv
   *.xml, *.json   → target/{{target.directory}}/documents
   anything else   → target/{{target.directory}}/other
source: sent → .done · upload keeps failing (3 retries, back-off) → .failed
```

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: The upload handles none of its errors, so that the calling route retries it and moves the source file to .failed if it never succeeds. |
| `routes/configuration-transfer-failures.camel.yaml` | error handling `transfer-failures`: A transfer that keeps failing is retried with an exponential back-off; the source file is then moved to .failed on the source server, where it can ... |
| `routes/route-send-to-target.camel.yaml` | route `send-to-target`: Writes the file on the target server under a temporary name, renamed once complete, so that nobody reads a half-written file. |
| `routes/route-sftp-to-sftp.camel.yaml` | route `sftp-to-sftp`: Moves each file dropped on the source server to the target server, sorted into a directory by type; an empty file is not sent. |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `source.host` / `source.port` / `source.directory` | `sftp.partner.example` / `22` / `inbox` | where files are picked up |
| `source.username` / `SOURCE_SFTP_PASSWORD` | `partner` / — | source credentials |
| `target.host` / `target.port` / `target.directory` | `sftp.archive.example` / `22` / `outbox` | where they are written |
| `target.username` / `TARGET_SFTP_PASSWORD` | `archive` / — | target credentials |
| `sftp.strict-host-key-checking` | `yes` | host keys are checked against `sftp.known-hosts-file` |
| `sftp.known-hosts-file` | `/deployments/ssh/known_hosts` | known hosts of both servers |

The full documentation — host keys, the failure path, testing with two local
SFTP servers — is in the wiki of this repository.
