%dw 2.0
output application/json
---
{ name: payload.customer.name, city: payload.customer.address.city, tags: payload.customer.*tag default [] }
