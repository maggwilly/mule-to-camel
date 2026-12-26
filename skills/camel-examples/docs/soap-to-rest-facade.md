# REST facade over a legacy SOAP service with an envelope template, XSLT 3.0 to JSON and SOAP faults turned into HTTP statuses

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

A legacy service that speaks SOAP, that new applications should not have to
call. The facade exposes a small REST/JSON contract, writes the SOAP envelope,
reads the answer with XPath and XSLT, and turns every way the legacy service can
fail into an HTTP status a client can act on. There are no generated Java classes, since the
envelope is a template and the answer a stylesheet.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/customers-api.camel.yaml` | REST contract: GET /api/legacy-customers/{customerId} |
| `routes/route-call-legacy-service.camel.yaml` | route `call-legacy-service`: Sends the getCustomer SOAP request and reads the answer. |
| `routes/route-get-legacy-customer.camel.yaml` | route `get-legacy-customer`: Answers a REST lookup by calling the legacy SOAP service, turning its envelope into JSON, and its SOAP faults into HTTP statuses. |
| `xslt/customer-to-json.xsl` | XSLT stylesheet |
| `application.properties` | configuration, every value overridable per environment |

## Statuses

| the legacy service | the client gets |
|---|---|
| answers the customer | 200, the JSON below |
| SOAP fault `soap:Client` (unknown customer, bad request) | 404 `customer.not_found`, with the faultstring |
| SOAP fault `soap:Server` | 502 `legacy.failed`, with the faultstring; logged `legacy.fault` |
| answers anything but an envelope | 502 |
| answers after `soap.timeout`, or not at all | 504 `legacy.unreachable` |

```json
{"customerId":"42","name":"FIREFLY INDUSTRIES SA","segment":"key-account",
 "creditLimit":{"amount":250000,"currency":"EUR"},"active":true,"customerSince":"1998-04-17"}
```

## The stylesheet

`xslt/customer-to-json.xsl` is XSLT 3.0, run by Saxon. It builds an XPath map
and writes it with `xsl:output method="json"`. Renaming a field, flattening the
legacy codes (`KEY_ACCOUNT` → `key-account`) or turning a status into a boolean
happens there, with no Java code.

## Configuration

| property | default | what it is |
|---|---|---|
| `soap.url` | `https://legacy.example.internal/ws/CustomerService` | SOAP endpoint |
| `soap.action` | `urn:example:legacy:customer:getCustomer` | SOAPAction header |
| `soap.timeout` | `5000` | ms before the call is abandoned (`responseTimeout`) |

## Running it locally, with WireMock as the legacy service

```bash
docker run -d --name legacy -p 18089:8080 wiremock/wiremock:3.9.1 --global-response-templating
mvn package
java -Dsoap.url=http://localhost:18089/legacy/CustomerService -Dsoap.timeout=3000 -jar target/quarkus-app/quarkus-run.jar
curl http://localhost:8080/api/legacy-customers/42
```

Stub a customer answer, a `soap:Client` fault, a `soap:Server` fault and a
delayed answer to see each status.

## Things worth knowing

- XPath uses `local-name()`, so the facade does not depend on the prefixes the
  legacy service chooses.
- The id is the only value written into the envelope, and only after it is
  checked to be digits, so nothing else from the caller reaches the legacy service.
- The fault text is written as a JSON string through Jackson, so that quotes in a
  legacy message cannot break the answer.

## Deploying on RMIA Platform

Create the integration from this template, set `soap.url` for each environment
(an endpoint inside the network is reached through a private link), and publish
the API on a gateway in API Manager.
