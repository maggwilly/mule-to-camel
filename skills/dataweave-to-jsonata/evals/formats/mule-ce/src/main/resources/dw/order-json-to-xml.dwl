%dw 2.0
output application/xml skipNullOn="everywhere"
ns o urn:orders
---
{
    o#order @(id: payload.id): {
        customer: payload.customer,
        lines: { (payload.lines map { line @(sku: $.sku): { qty: $.qty, note: $.note } }) }
    }
}
