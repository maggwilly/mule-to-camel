# Formats other than JSON

## XML → JSON

`xj:identity?transformDirection=XML2JSON`:

- everything becomes **text**: convert afterwards in JSONata (`$number(x)`);
- a repeated element becomes a list, a single one does not: `[ ]` in JSONata;
- attributes are not documented: if the script reads `.@id`, go through an XSLT sheet or XPath;
- namespaces: DataWeave tells them apart (`ns0#Order`), `xj` ignores them. Two elements with the same local name need a sheet.

A sheet given instead of `identity` can set the types: `xj:type="int|float|boolean|object|array|null|string"` and `xj:name`, namespace `http://camel.apache.org/component/xj`.

For a few values only: `setVariable` with `xpath`, without converting the whole document. An `xpath` compares texts; specify `resultType`.

## JSON → XML

Prepare in JSONata an object that already has the right order and names, then `xj:xslt/x.xsl?transformDirection=JSON2XML`. The raw output of `xj` is `<object><field xj:type="…">`: the XSLT sheet gives it the expected shape. What DataWeave decides through options and the sheet must state:

| DataWeave | To reproduce |
|---|---|
| `inlineCloseOn`, `nullValueOn` | `<a/>` or `<a></a>` |
| `skipNullOn="everywhere"` | omit the null element |
| `writeDeclaration=false` | `omit-xml-declaration="yes"` |
| `encoding` | `<xsl:output encoding>` |
| key repeated in an object | loop in the sheet: JSON has no duplicate key |

## XML → XML

`xslt-saxon:xslt/x.xsl`, with the sheet in the classpath (since Camel 4.22, a sheet read from disk is refused). `$payload.a.*b` becomes `xsl:for-each`, `mapObject` becomes a template.

Compare XML by its structure (Citrus does), not as text.

## CSV

DataWeave: `,` separator, first line as header, **all** values as text. Camel: `unmarshal: csv` with `useMaps: true`, then JSONata. Check quotes, line breaks inside a field, final line, BOM. Large file: `lazyLoad` and streaming `split`.

## Fixed-width text, copybook, EDI

`bindyFixed` or `flatpack` for columns. `flatpack` reads its columns from a file, without a Java class: prefer it to `bindy`, whose model is a class. Copybook and EDI (`x12`, `edifact`): `smooks`, in JVM mode.

## Forms and multipart

`application/x-www-form-urlencoded`: the route reads the headers created by `platform-http`. Incoming `multipart/form-data`: attachments of the message; outgoing: `mimeMultipart` format, or the `multipartUpload` option of the `http` component for a single file.

## Java objects

`output application/java` almost never leaves the application: treat it as intermediate JSON. Do not recreate the classes. Only when a reused bean of the Mule project requires its own type: `unmarshal` with that class.
