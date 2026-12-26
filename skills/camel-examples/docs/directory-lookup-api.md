# REST API over an LDAP directory that returns a person with manager and groups, refuses filter injection and answers 503 when the directory is down

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

Applications need to know who someone is, which means name, e-mail, title, manager and groups.
The directory knows, but speaking LDAP, holding a bind account and parsing
attributes is not what each application should do. The API answers one
question — `GET /api/people/{uid}` — in JSON, with a read-only account, and
refuses any uid that could change the meaning of the LDAP filter.

`GET /api/people/{uid}` → uid checked → `ldap` search of the person → search of
the manager → search of the groups listing the person (`member=<dn>`) → JSONata
`mapping/person.jsonata` → 200.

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

## Answers

```json
{"uid":"ada.lovelace","displayName":"Ada Lovelace","firstName":"Ada","lastName":"Lovelace",
 "email":"ada.lovelace@firefly.example","title":"Integration Engineer","department":"OPS","employeeNumber":"E-1042",
 "manager":{"uid":"claire.martin","displayName":"Claire Martin","email":"claire.martin@firefly.example","title":"Head of Operations"},
 "groups":["integration-team","vpn-users"]}
```

| the request | the caller gets |
|---|---|
| a known uid | 200, as above |
| an unknown uid | 404 `person.not_found` |
| a uid with characters outside `a-z 0-9 . _ -` (`x)(uid=*`) | 400 `uid.invalid`; the directory is not called |
| the directory down, slow past `ldap.read-timeout`, or refusing the service account | 503 with `Retry-After: 30`; the reason is logged |

The tests against OpenLDAP covered a person with a manager and two groups, a manager, an
unknown uid, an injection attempt, the directory paused, and a wrong service
password.

## Things worth knowing

- The groups are found by searching `groupOfNames` entries that list the person,
  which works on any directory; `memberOf` needs an overlay that not every
  directory has.
- The search results are `javax.naming` objects, which a short Groovy script in
  `route-search-results-to-json` turns into JSON, one list per
  multi-valued attribute.
- In that script, a Groovy `Matcher` used as a condition already moves to its
  first match, so calling `find()` after it looks for a second one and finds none.
  The test is written `matcher != null && matcher.find()`.
- The JNDI connection pool is on (`com.sun.jndi.ldap.connect.pool`).

## Deploying on RMIA Platform

See [How to use](How-to-use). Publish the API on a gateway in API Manager, behind
an authentication policy, because the directory holds personal data.
