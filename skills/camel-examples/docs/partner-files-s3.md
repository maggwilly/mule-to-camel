# Partner files from S3, aggregated per warehouse, with a quarantine bucket

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

Partners drop stock movement files (CSV) in a bucket. Each file is checked row by
row. One bad row and the whole file is set aside, since a partial import of a
partner's file is worse than none. The rows of valid files, whichever partner
sent them, are gathered per warehouse and written as one summary per warehouse
and per window.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/route-aggregate-by-warehouse.camel.yaml` | route `aggregate-by-warehouse`: Gathers the movements of each warehouse, whichever partner sent them, and writes one summary per warehouse when the window closes or enough movemen... |
| `routes/route-pick-up-partner-files.camel.yaml` | route `pick-up-partner-files`: Reads each stock movement file partners drop in the bucket. |
| `mapping/movements.jsonata` | JSONata mapping |
| `mapping/warehouse-summary.jsonata` | JSONata mapping |
| `application.properties` | configuration, every value overridable per environment |

## Error handling

| what is wrong | what happens |
|---|---|
| a quantity is not a whole number, a column is empty | the whole file goes to the quarantine bucket under the same key; `file.quarantined` gives the line and the reason |
| the file is not a CSV with the expected header | same |
| S3 is unreachable | the file stays in the drop bucket and is read again at the next poll |

Moving a file back from quarantine to the drop bucket processes it again.

### The aggregation is in memory

The movements waiting for their window are held in memory, so a restart within a
window loses them, although their files were already removed from the drop
bucket. Where that matters, give the `aggregate` a persistent
`aggregationRepository` (JDBC), or shorten the window.

## The file

```csv
partnerId,warehouse,sku,quantity
P-01,PAR-1,SKU-1,10
P-01,PAR-1,SKU-2,-3
```

A negative quantity is a stock decrease.

## Configuration

| property | default | what it is |
|---|---|---|
| `s3.region` | `eu-west-3` | AWS region |
| `s3.access-key` / `s3.secret-key` | `${S3_ACCESS_KEY}` / `${S3_SECRET_KEY}` | credentials |
| `s3.override-endpoint` / `s3.endpoint` / `s3.force-path-style` | `false` / AWS / `false` | set them for MinIO, Ceph or another S3-compatible store |
| `s3.bucket.drop` / `s3.bucket.quarantine` / `s3.bucket.results` | `partner-drop` / `partner-quarantine` / `partner-results` | buckets |
| `s3.poll-delay` | `10000` | ms between reads of the drop bucket |
| `aggregate.window-ms` | `60000` | a warehouse summary is written this long after its first movement |
| `aggregate.max-movements` | `1000` | or as soon as it holds this many |

## Running it locally, with S3Mock

```bash
docker run -d --name s3 -p 19090:9090 adobe/s3mock:4.2.0
for b in partner-drop partner-quarantine partner-results; do curl -X PUT http://localhost:19090/$b; done
mvn package
S3_ACCESS_KEY=test S3_SECRET_KEY=test java -Ds3.override-endpoint=true -Ds3.endpoint=http://localhost:19090 \
  -Ds3.force-path-style=true -Ds3.poll-delay=1000 -Daggregate.window-ms=5000 -jar target/quarkus-app/quarkus-run.jar
printf 'partnerId,warehouse,sku,quantity\nP-01,PAR-1,SKU-1,10\n' | curl -X PUT --data-binary @- http://localhost:19090/partner-drop/p01.csv
```

## Things worth knowing

- The S3 headers of a file (its length among them) are dropped before a summary
  is written; otherwise the summary is cut to the length of the file it came from.
- `$error()` in a JSONata mapping stops the exchange with its message, which is
  how one bad row refuses the whole file.

## Deploying on RMIA Platform

Create the integration from this template, keep the S3 keys in Secret Manager as
`S3_ACCESS_KEY` and `S3_SECRET_KEY`, and run a single replica, because two consumers
would split the same window between them.
