# soap-to-rest-facade

A REST/JSON API in front of a legacy SOAP service. The envelope is written for
it, the answer is turned into JSON by an XSLT 3.0 stylesheet, and its SOAP faults
are turned into HTTP statuses.

```
GET /api/legacy-customers/{id} ──▶ SOAP getCustomer ──▶ {{soap.url}}
  customer           → xslt-saxon → JSON, 200
  Client fault       → 404
  Server fault       → 502
  late / unreachable → 504
```

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/customers-api.camel.yaml` | REST contract: GET /api/legacy-customers/{customerId} |
| `routes/route-call-legacy-service.camel.yaml` | route `call-legacy-service`: Sends the getCustomer SOAP request and reads the answer. |
| `routes/route-get-legacy-customer.camel.yaml` | route `get-legacy-customer`: Answers a REST lookup by calling the legacy SOAP service, turning its envelope into JSON, and its SOAP faults into HTTP statuses. |
| `xslt/customer-to-json.xsl` | XSLT stylesheet |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `soap.url` | `https://legacy.example.internal/ws/CustomerService` | SOAP endpoint |
| `soap.action` | `urn:example:legacy:customer:getCustomer` | SOAPAction header |
| `soap.timeout` | `5000` | ms before the call is abandoned |

The full documentation is in the wiki of this repository.
