# partner-files-s3

Stock movement files dropped by partners in an S3 bucket, checked row by row,
aggregated per warehouse over a time window and written back as one summary per
warehouse. A file with a bad row goes whole to a quarantine bucket.

```
aws2-s3 {{s3.bucket.drop}} ──▶ csv ──▶ jsonata (every row checked)
  bad row      → whole file to {{s3.bucket.quarantine}}, with the reason in the log
  valid file   → split ──▶ aggregate by warehouse (window or size)
                 ──▶ summary → {{s3.bucket.results}}/warehouse=<w>/<time>.json
```

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/route-aggregate-by-warehouse.camel.yaml` | route `aggregate-by-warehouse`: Gathers the movements of each warehouse, whichever partner sent them, and writes one summary per warehouse when the window closes or enough movemen... |
| `routes/route-pick-up-partner-files.camel.yaml` | route `pick-up-partner-files`: Reads each stock movement file partners drop in the bucket. |
| `mapping/movements.jsonata` | JSONata mapping |
| `mapping/warehouse-summary.jsonata` | JSONata mapping |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `s3.region` / `S3_ACCESS_KEY` / `S3_SECRET_KEY` | `eu-west-3` | access to S3 |
| `s3.bucket.drop` / `quarantine` / `results` | `partner-drop` / `partner-quarantine` / `partner-results` | buckets |
| `aggregate.window-ms` / `aggregate.max-movements` | `60000` / `1000` | when a warehouse summary is written |

The full documentation is in the wiki of this repository.
