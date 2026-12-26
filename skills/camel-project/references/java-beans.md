# Java beans, the last resort

A bean is accepted when no component, EIP, data format or expression language of the catalogue does the job. The aim is **zero project class**; three small ones is already a lot. The projects of the **camel-examples** skill have none.

A bean does not mean a Java class: `beans.camel.yaml` can declare a class that a library already provides (`MemoryIdempotentRepository`), or build a connection or a key in a few lines of script. See `find.py search bean`.

## Usually no Java is needed

| Need | Use instead |
|---|---|
| call a service, a database, a queue, a file | the component (`http`, `sql`, `jms`, `file`…) |
| map or rename fields, filter, group, sort | JSONata file |
| amounts, rounding, named time zones, hashes, HMAC, UUID | `$dw…` functions of `M2cFunctions` |
| XML names, attributes, namespaces, recursion | XSLT with `xslt-saxon` |
| CSV, fixed width, EDI | `csv`, `bindy`, `flatpack`, `smooks` |
| condition, header, text assembly | `simple` |
| merge the results of several calls | `aggregate` / `multicast` with a standard strategy, then JSONata |
| retry, duplicate, throttle, delay, cache | `redeliveryPolicy`, `idempotentConsumer`, `throttle`, `delay`, `caffeine-cache` |
| validate a message | contract, `json-validator`, `validator`, `bean-validator` |
| encrypt, sign, compress | `crypto`, `pgp`, `xmlSecurity`, `gzipDeflater`, `zipFile` |
| route and validate requests by the contract | `rest` with `openApi` and `clientRequestValidation` |
| turn exceptions into answers | `onException` (`patterns.md`) |

## When a bean is legitimate

- an algorithm specific to the business that JSONata cannot express readably: a proprietary check digit, a scoring formula, a binary layout;
- a vendor library with no component;
- a class that the Mule application already called with `java:invoke`: reuse it as is (`from: mule`), after checking that no component replaces it.

## Shape

One public method, simple input and output, no state, no input/output, no route. The bean returns the missing value; JSONata keeps the mapping.

```java
package m2c;

import io.quarkus.runtime.annotations.RegisterForReflection;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Named;

/** Check digit of the partner's file number (weights 7-3-1). */
@ApplicationScoped
@Named("fileCheckDigit")
@RegisterForReflection
public class FileCheckDigit {
    public String compute(String number) {
        int sum = 0;
        for (int i = 0; i < number.length(); i++) sum += Character.digit(number.charAt(i), 10) * new int[] {7, 3, 1}[i % 3];
        return String.valueOf(sum % 10);
    }
}
```

```yaml
- setVariable:
    name: checkDigit
    method: {ref: fileCheckDigit, method: "compute(${variable.fileNumber})"}
```

## Justification in `camel/JAVA.yaml`

```yaml
FileCheckDigit:
  need: check digit with weights 7-3-1 expected by the partner's file format
  considered:
    jsonata: possible, but unreadable and wrong above 15 digits (floating point)
    groovy: this would be the same code, without a compiler
LegacyScoring:
  need: scoring class already called by the Mule application through java:invoke
  from: mule
```

`scaffold.py check` refuses: a class that is not justified, a `considered` name that is not in the catalogue, network, SQL, file or queue access, a `RouteBuilder`, more than 60 lines of code, more than three classes, a bean that no route uses. Beyond the two size limits, a person can approve with `approvedBy: <name>`; the agent never writes that field on its own.

A second project needs the same bean: move it to `M2cFunctions` or to a template with the **capitalize** skill.
