# SFTP to SFTP file transfer, sorted by type, with retries and a failed folder

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

A partner drops files on an SFTP server; they must end on another SFTP server,
sorted by type, never half-written, and never lost when the target is down. The
source file is only moved away once the upload has succeeded.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: The upload handles none of its errors, so that the calling route retries it and moves the source file to .failed if it never succeeds. |
| `routes/configuration-transfer-failures.camel.yaml` | error handling `transfer-failures`: A transfer that keeps failing is retried with an exponential back-off; the source file is then moved to .failed on the source server, where it can ... |
| `routes/route-send-to-target.camel.yaml` | route `send-to-target`: Writes the file on the target server under a temporary name, renamed once complete, so that nobody reads a half-written file. |
| `routes/route-sftp-to-sftp.camel.yaml` | route `sftp-to-sftp`: Moves each file dropped on the source server to the target server, sorted into a directory by type; an empty file is not sent. |
| `application.properties` | configuration, every value overridable per environment |

## Error handling

| what happens | what the route does | where the source file ends |
|---|---|---|
| upload succeeds | written as `<name>.part`, renamed to `<name>` | `.done` |
| empty file | logged `file.empty`, not sent | `.done` |
| target unreachable, refused login, disk full | retried 3 times (2 s, 4 s, 8 s), then logged `file.failed` | `.failed` |
| source unreachable | the consumer retries on its next poll | stays where it is |

Moving a file back from `.failed` to `{{source.directory}}` sends it again.

The temporary name matters on the target side, because whoever reads the target
directory then never sees a partial file under its final name.

## Host keys

`strictHostKeyChecking` is `yes`, so both servers' keys must be in
`sftp.known-hosts-file`, and an unknown or changed key stops the transfer.
Build the file with `ssh-keyscan`:

```bash
ssh-keyscan -p 22 sftp.partner.example sftp.archive.example > known_hosts
```

and mount it at `/deployments/ssh/known_hosts` (from a secret on RMIA Platform).
`useUserKnownHostsFile` is `false`, so the user's own `~/.ssh/known_hosts` is
neither read nor written.

## Configuration

| property | default | what it is |
|---|---|---|
| `source.host`, `source.port` | `sftp.partner.example`, `22` | source server |
| `source.directory` | `inbox` | directory polled |
| `source.username` | `partner` | source user |
| `source.password` | `${SOURCE_SFTP_PASSWORD:}` | from the environment |
| `source.poll.delay` | `10000` | ms between polls |
| `target.host`, `target.port` | `sftp.archive.example`, `22` | target server |
| `target.directory` | `outbox` | root of the sorted directories, created as needed |
| `target.username` | `archive` | target user |
| `target.password` | `${TARGET_SFTP_PASSWORD:}` | from the environment |
| `sftp.strict-host-key-checking` | `yes` | `no` only for a local test |
| `sftp.known-hosts-file` | `/deployments/ssh/known_hosts` | known hosts of both servers |
| `transfer.max-redeliveries` | `3` | retries of a failed upload |
| `transfer.redelivery-delay` | `2000` | first retry delay, doubled each time |

Passwords are passed as `RAW(...)` in the endpoint, so characters such as `+`
or `&` reach the server unchanged.

## Running it locally, with two SFTP servers

```bash
docker run -d --name sftp-source -p 2222:22 atmoz/sftp partner:partner-pass:::inbox
docker run -d --name sftp-target -p 2223:22 atmoz/sftp archive:archive-pass:::outbox
docker exec sftp-source sh -c 'cd /home/partner/inbox && printf "a,b\n1,2\n" > orders.csv \
  && printf "<order/>" > order.xml && : > empty.txt && chown partner:users *'

mvn package
SOURCE_SFTP_PASSWORD=partner-pass TARGET_SFTP_PASSWORD=archive-pass java \
  -Dsource.host=localhost -Dsource.port=2222 -Dtarget.host=localhost -Dtarget.port=2223 \
  -Dsftp.strict-host-key-checking=no -Dsftp.known-hosts-file=/tmp/test_known_hosts \
  -Dsource.poll.delay=2000 -jar target/quarkus-app/quarkus-run.jar

docker exec sftp-target find /home/archive/outbox -type f
```

To see the failure path, stop the target (`docker stop sftp-target`) and drop
another file. It is retried, then moved to `/home/partner/inbox/.failed`.

## Things worth knowing

- **Empty files need `readLockMinLength: 0`.** With `readLock: changed` the
  default minimum length is 1, and an empty file is never picked up at all.
- **The sorting reads `${file:ext}`.** It was checked with single-extension
  names (`orders.csv`, `order.xml`, `notes.txt`); check how your multi-dot
  names (`report.tar.gz`) are read before relying on them. `${file:ext.single}`
  does not exist in Camel 4.22 and fails at start-up.
- **The upload route has no error handler of its own**, so that the consuming
  route sees the failure, retries it and moves the file to `.failed`.

## Deploying on RMIA Platform

Create the integration from this template, set both servers for each
environment, keep the two passwords in Secret Manager (given to the integration
as `SOURCE_SFTP_PASSWORD` and `TARGET_SFTP_PASSWORD`), and mount the known
hosts file from a secret at `sftp.known-hosts-file`.
