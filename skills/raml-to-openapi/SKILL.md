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
3. The contract says what the application does for its callers: add a business status that a test shows to be missing. Refusals of the HTTP layer (405, 406, 415) need not be listed.
4. The `operationId`s become the names of the Camel routes. Choose them now; changing them later breaks the routes: Camel serves this file and calls `direct:<operationId>`.
5. Check `servers`: its path is the base path of the API in Camel.

Once the migration is finished, the lead publishes the file in the schema registry of RMIA Platform (**rmia-publish** skill).

Fragments published on Anypoint Exchange (`exchange_modules/`) must be present on disk. Otherwise ask for their export: access requires credentials.
