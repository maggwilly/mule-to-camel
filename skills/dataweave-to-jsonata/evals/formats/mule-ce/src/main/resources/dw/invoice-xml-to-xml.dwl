%dw 2.0
output application/xml
---
{ invoice: { number: payload.doc.@num, (payload.doc.*item map { row: { code: $.code, amount: ($.qty as Number) * ($.price as Number) } }) } }
