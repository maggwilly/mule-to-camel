# Conversion rules

| RAML | OpenAPI 3.0.3 |
|---|---|
| `string`, `number`, `integer`, `boolean`, `object`, `array`, `any` | identical; `any`: empty schema |
| `date-only`, `datetime` | `date`, `date-time` |
| `time-only`, `datetime-only` | text with a pattern: OpenAPI has no equivalent format |
| `file` | `string` / `binary`; `fileTypes` kept as an extension |
| `int8` to `int64`, `long`, `float`, `double` | `int32`, `int64`, `float`, `double` |
| `prop?` or `required: false` | absent from `required` |
| `T \| nil`, `T?` | `nullable: true` |
| `A \| B` | `anyOf` |
| `type: Parent` with properties | `allOf` |
| `[A, B]` (multiple inheritance) | `allOf` |
| `discriminator`, `discriminatorValue` | `discriminator` with a `mapping` table |
| `/pattern/: type` | `additionalProperties`; the pattern is lost |
| `additionalProperties: false` | identical |
| included JSON Schema | embedded; `const`, type lists and exclusive bounds adapted |
| included XSD | kept aside, validated in the route |
| `traits`, `resourceTypes` | expanded; the value closest to the method wins |
| `<<param \| !singularize>>` and the other functions | computed |
| `uses` | types prefixed `library.Type` |
| global `mediaType` | applied to bodies that specify none |
| `queryString` | object parameter with style `form` |
| `securitySchemes` | `oauth2`, `http basic`, `http digest`, `apiKey`; `Pass Through` and `x-…`: `apiKey` |
| `securedBy: [null, x]` | optional security |
| annotations `(x)` | `x-…` |
| RAML 0.8 | parameters optional by default, `schemas` read as types |

RAML reads YAML 1.2: `yes`, `no`, `on` and a date stay text. The converter keeps this behaviour.
