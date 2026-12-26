# CSV files loaded into PostgreSQL, line by line, with rejects set aside

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

Order exports arrive as CSV files in a directory. Each file is read once, its
rows become typed order lines, and each line is inserted in the `order_lines`
table. The database's own constraints decide what is acceptable. A line it
refuses is written to a rejects file, and the rest of the file is still loaded.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/route-csv-to-database.camel.yaml` | route `csv-to-database`: Picks up each CSV order export, turns its rows into typed order lines and inserts them; a line the database refuses is set aside, a file that canno... |
| `mapping/order-lines.jsonata` | JSONata mapping |
| `db/migration/V1__order_lines.sql` | Flyway migration, run at start-up |
| `data/orders.csv` | sample input, not read by the routes |
| `application.properties` | configuration, every value overridable per environment |

## Error handling, at three levels

| what is wrong | example | what happens |
|---|---|---|
| a value is not a number | `quantity` = `two` | JSONata fails, **nothing** from the file is inserted, the file moves to `.failed` |
| the database refuses a line | quantity `0`, negative price, the same line twice | that line goes to `<file>.rejected.jsonl`, the others are inserted, the file moves to `.done` |
| the database is down | connection refused | the exchange fails, the file moves to `.failed`; put it back to retry |

The constraints that refuse lines are in the migration:

```sql
quantity    integer        not null check (quantity > 0),
unit_price  numeric(12, 2) not null check (unit_price >= 0),
unique (source_file, order_id, sku)
```

The `unique` constraint also makes a file safe to load twice, since the second time
every line is a duplicate and lands in the rejects file.

Lines are inserted one by one, without a transaction around the file, so when the
database fails half-way, the lines before are kept. Load the file again after
the fix; the duplicates are rejected, the missing lines are inserted.

## The CSV

```csv
orderId,customer,sku,quantity,unitPrice
SO-4821,Firefly,0406654608,2,34.45
```

A sample is in `src/main/resources/data/orders.csv`. It is not what the route
reads. The `file:` endpoint reads the filesystem, so copy it into
`csv.input.dir`, or mount a volume there.

## Configuration

| property | default | what it is |
|---|---|---|
| `csv.input.dir` | `/deployments/data` | directory polled for `*.csv` |
| `csv.rejected.dir` | `/deployments/data/rejected` | where `<file>.rejected.jsonl` is written |
| `csv.poll.delay` | `10000` | ms between polls of the directory |
| `quarkus.datasource.jdbc.url` | `jdbc:postgresql://localhost:5432/orders` | database |
| `quarkus.datasource.username` | `orders` | user |
| `quarkus.datasource.password` | `${DB_PASSWORD:}` | read from the `DB_PASSWORD` environment variable |
| `quarkus.flyway.migrate-at-start` | `true` | creates and upgrades the table at start-up |

## Running it locally

```bash
docker run -d --name orders-db -p 15432:5432 -e POSTGRES_DB=orders \
  -e POSTGRES_USER=orders -e POSTGRES_PASSWORD=orders-local postgres:16-alpine

mvn package
DB_PASSWORD=orders-local java \
  -Dquarkus.datasource.jdbc.url=jdbc:postgresql://localhost:15432/orders \
  -Dcsv.input.dir=/tmp/csv-in -Dcsv.rejected.dir=/tmp/csv-rejected -Dcsv.poll.delay=1000 \
  -jar target/quarkus-app/quarkus-run.jar

cp src/main/resources/data/orders.csv /tmp/csv-in/
docker exec orders-db psql -U orders -d orders -c "select * from order_lines"
```

## Things worth knowing

- **A list of maps for the SQL component.** `:#name` parameters are read from
  the body when it is a `Map`; `:#${…}` evaluates an expression, here the file
  name kept in a property.
- **`CamelSplitSize` exists only on the split pieces**, not on the message after
  the split; the summary is logged from inside the split, on the last piece.
- **`trim: false`** on the `simple` that adds the newline to a rejected line.
  Expressions are trimmed by default, and the lines would run together.
- **`readLock: changed`** waits until a file stops growing before reading it.

## Deploying on RMIA Platform

Create the integration from this template, mount a volume at `csv.input.dir`
(Storages in Runtime Manager), set the database URL for each environment, and
keep the password in Secret Manager, given to the integration as `DB_PASSWORD`.
