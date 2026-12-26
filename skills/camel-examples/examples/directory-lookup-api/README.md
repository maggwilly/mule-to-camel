# directory-lookup-api

A read-only REST API over the company LDAP directory. It returns a person by uid, with the
manager and the groups, in the API's own JSON; the uid is checked before it is
written into an LDAP filter.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/beans.camel.yaml` | beans: `ldapEnvironment` |
| `routes/configuration-directory-unavailable.camel.yaml` | error handling `directory-unavailable`: A directory that cannot be reached, or refuses the service account, is answered 503; the caller tries again later and the reason is logged for the ... |
| `routes/people-api.camel.yaml` | REST contract: GET /api/people/{uid} |
| `routes/route-get-person.camel.yaml` | route `get-person`: Finds a person in the directory by uid, with the manager and the groups, and answers in the API's own JSON; the uid is checked before it is written... |
| `routes/route-search-results-to-json.camel.yaml` | route `search-results-to-json`: Turns the LDAP search results into a JSON array, one object per entry with its DN and attributes, a list for multi-valued ones; the uid of a manage... |
| `mapping/person.jsonata` | JSONata mapping |
| `application.properties` | configuration, every value overridable per environment |

| property | default | what it is |
|---|---|---|
| `ldap.url` / `ldap.bind-dn` / `LDAP_BIND_PASSWORD` | `ldaps://ldap.example.internal:636` | directory and read-only service account |
| `ldap.people-base` / `ldap.groups-base` | `ou=people,…` / `ou=groups,…` | where people and groups are |

The full documentation is in the wiki of this repository, on the pages Home,
How to use and Enterprise use cases.
