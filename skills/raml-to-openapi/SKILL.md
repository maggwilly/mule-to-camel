---
name: raml-to-openapi
description: Converts a RAML 1.0 or 0.8 contract to OpenAPI 3.0.3 with stable operationIds, or normalises an existing OpenAPI contract. Use whenever a project contains RAML to turn into OpenAPI or a contract must drive Camel routes.
---
# RAML to OpenAPI

```bash
python "${CLAUDE_SKILL_DIR}/scripts/convert.py" <contract> work/<app>/contract/openapi.yaml
```

Resolves includes, libraries, traits, resource types, overlays and extensions. Also accepts an OpenAPI 3 contract, and then adds the missing `operationId`s. Rules: `references/rules.md`.

## Losses

The gate closes on what OpenAPI 3.0 cannot express (pattern property, XSD, OAuth 1.0…). For each one: accept it and write it in `contract/decisions.yaml`, or check it in the route.

## Review

1. As many operations as in the RAML, with the same statuses.
2. `property?` (optional) and `type | nil` (null allowed) are two different things.
3. Publish a contract that says **what Mule does**: if a test shows a status missing from the contract, add it.
4. The `operationId`s become the names of the Camel routes. Choose them now; changing them later breaks the routes.

Fragments published on Anypoint Exchange (`exchange_modules/`) must be present on disk. Otherwise ask for their export: access requires credentials.
