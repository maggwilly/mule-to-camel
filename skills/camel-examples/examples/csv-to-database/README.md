# csv-to-database

Picks up CSV order exports from a directory, turns each row into a typed order
line with JSONata, and inserts the lines in PostgreSQL. A line the database
refuses is set aside; a file that cannot be read is moved aside whole.

```
file {{csv.input.dir}}/*.csv ──▶ csv (useMaps) ──▶ json ──▶ jsonata order lines
  ──▶ split ──▶ sql insert into order_lines
                 doCatch DataIntegrityViolationException → {{csv.rejected.dir}}/<file>.rejected.jsonl
file done → .done · file unreadable → .failed
```

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/route-csv-to-database.camel.yaml` | route `csv-to-database`: Picks up each CSV order export, turns its rows into typed order lines and inserts them; a line the database refuses is set aside, a file that canno... |
| `mapping/order-lines.jsonata` | JSONata mapping |
| `db/migration/V1__order_lines.sql` | Flyway migration, run at start-up |
| `data/orders.csv` | sample input, not read by the routes |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `csv.input.dir` | `/deployments/data` | directory polled |
| `csv.rejected.dir` | `/deployments/data/rejected` | where refused lines are written |
| `quarkus.datasource.jdbc.url` | `jdbc:postgresql://localhost:5432/orders` | database |
| `quarkus.datasource.username` / `DB_PASSWORD` | `orders` / — | credentials |

The table is created by Flyway at start-up from
`src/main/resources/db/migration/V1__order_lines.sql`.

The full documentation — the three levels of failure, the table, testing with a
local PostgreSQL — is in the wiki of this repository.
