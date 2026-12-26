%dw 2.0
output application/json
---
payload map { name: $.name, age: $.age as Number, city: $.city }
