%dw 2.0
output application/json
---
{user: Mule::p("secure::db.user"), n: payload.n}
