# Formats other than JSON

One working chain per direction, equal to Mule on its samples: `evals/formats/` (`analysis/transformations.json` gives the steps, `camel/src/main/resources` the mappings and sheets). Start from it.

## XML → JSON

`xj:identity?transformDirection=XML2JSON`:

- the root element disappears: `<customer><name>` gives `{"name": …}`, without `customer`;
- everything becomes **text**: convert afterwards in JSONata (`$number(x)`);
- a repeated element becomes a list, a single one does not: `[ ]` in JSONata;
- if the script reads an attribute (`.@id`), put an XSLT sheet before `xj` that turns attributes into elements;
- an empty element is `null` for DataWeave: map the empty text or object to `null` in JSONata;
- namespaces: DataWeave tells them apart (`ns0#Order`), `xj` ignores them. Two elements with the same local name need a sheet.

A sheet given instead of `identity` can set the types: `xj:type="int|float|boolean|object|array|null|string"` and `xj:name`, namespace `http://camel.apache.org/component/xj`.

For a few values only: `setVariable` with `xpath`, without converting the whole document. An `xpath` compares texts; specify `resultType`.

## JSON → XML

`xj:xslt/x.xsl?transformDirection=JSON2XML`, after a JSONata step when values must be computed. The sheet receives `<object><field xj:name="id" xj:type="string">` and gives it the expected shape: select by `*[@xj:name='id']`. What DataWeave decides through options and the sheet must state:

| DataWeave | To reproduce |
|---|---|
| `inlineCloseOn`, `nullValueOn` | `<a/>` or `<a></a>` |
| `skipNullOn="everywhere"` | omit the null element |
| `writeDeclaration=false` | `omit-xml-declaration="yes"` |
| `encoding` | `<xsl:output encoding>` |
| key repeated in an object | loop in the sheet: JSON has no duplicate key |
| computed number | Mule keeps trailing zeros (`2 * 1.255` is written `2.510`); `xs:decimal` drops them: use `format-number` if a consumer reads the text |

## XML → XML

`xslt-saxon:xslt/x.xsl`, with the sheet in the classpath (since Camel 4.22, a sheet read from disk is refused). `$payload.a.*b` becomes `xsl:for-each`, `mapObject` becomes a template.

Compare XML by its structure (Citrus does), not as text.

## CSV

DataWeave: `,` separator, first line as header, **all** values as text. Camel: `unmarshal: csv` with `useMaps: true`, then JSONata. DataWeave escapes with `\`, not by doubling quotes: `dataformat:csv:unmarshal?useMaps=true&escape=%5C`. Output identical to Mule: `dataformat:csv:marshal?header=a,b&quoteMode=NONE&escape=%5C` (separators escaped, no quotes added, lines ended by CR LF). Check line breaks inside a field, final line, BOM. Large file: `lazyLoad` and streaming `split`.

## Fixed-width text, copybook, EDI

`bindyFixed` or `flatpack` for columns. `flatpack` reads its columns from a file, without a Java class: prefer it to `bindy`, whose model is a class. Copybook and EDI (`x12`, `edifact`): `smooks`, in JVM mode.

## Forms and multipart

`application/x-www-form-urlencoded`: the route reads the headers created by `platform-http`. Incoming `multipart/form-data`: attachments of the message; outgoing: `mimeMultipart` format, or the `multipartUpload` option of the `http` component for a single file.

## Java objects

`output application/java` almost never leaves the application: treat it as intermediate JSON. Do not recreate the classes. Only when a reused bean of the Mule project requires its own type: `unmarshal` with that class.
