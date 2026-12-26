%dw 2.0
output application/json
ns o urn:orders
---
{
    id: payload.o#order.@id,
    customer: payload.o#order.customer,
    total: payload.o#order.total as Number,
    lines: payload.o#order.lines.*line map { sku: $.@sku, qty: $.qty as Number, note: $.note }
}
