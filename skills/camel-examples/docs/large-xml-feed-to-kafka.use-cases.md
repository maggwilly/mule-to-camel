# Enterprise use cases of Large XML Product Feed to Kafka

[Home](Home) · [How to use](How-to-use) · Enterprise use cases

The template turns a large XML file into a stream of events, whatever its size,
without stopping on the few entries that are wrong.

## Supplier catalogues for an industrial distributor (wholesale, MRO)

A distributor of industrial supplies receives the catalogues of 300 suppliers in
BMEcat, from a few thousand to two million articles each, and feeds its product
information management and its webshop.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Sender | Suppliers' catalogue exports | Partners | SFTP or upload portal, BMEcat 2005 XML |
| Target | Kafka `catalog.products`, read by the PIM and the search index | Company cluster | Kafka |

- **Adapt** — the mapping to the PIM's product model; one directory per
  supplier, its id in the key.
- **Why this template** — a 2 GB catalogue is read with the memory of a small
  container; one article with a missing price does not block the catalogue.

## Product feeds for marketplaces (retail)

A retailer receives the feeds of the brands it resells, in XML, every night, and
publishes the changes to its marketplace connectors.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Sender | Brands' product feeds | SaaS PIMs of the brands | HTTPS download to the volume, XML |
| Target | Kafka, read by the marketplace connectors | Cloud | Kafka |

- **Adapt** — `xtokenize` on the feed's item element and its namespace; a
  compacted topic so that the last version of each product is kept.

## Regulatory data exports (pharmaceuticals, chemicals)

Reference data (medicinal products, safety data sheets) is published by
authorities as large XML exports, updated weekly.

| Role | System | Hosting | Protocol |
|---|---|---|---|
| Sender | Regulatory database export | Public authority | HTTPS download, XML |
| Target | Kafka, read by the product compliance system | On-premise cluster | Kafka |

- **Adapt** — the element to split on; a rejected entry reviewed by compliance
  rather than dropped.

## When it does not fit

- For a CSV file, see `csv-to-database`, or `partner-files-s3` for files in a bucket.
- If the XML must be checked as a whole before anything is published, validate the
  file with `validator` first, which reads it whole.
