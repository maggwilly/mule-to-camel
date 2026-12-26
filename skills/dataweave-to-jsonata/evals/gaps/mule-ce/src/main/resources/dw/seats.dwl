%dw 2.0
output application/json
---
{ free: max([payload.capacity - payload.booked, 0]), note: payload.note }
