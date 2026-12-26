# HR joiners, movers and leavers applied to LDAP as LDIF, with accounts created, changed, and moved out of groups on departure

Home · [How to use](How-to-use) · [Enterprise use cases](Enterprise-use-cases)

The HR system knows who arrives, who changes job and who leaves; the directory
decides who can log in and what they can reach. The integration turns each HR
event into the LDIF changes of the directory and applies them. A leaver is the
case that matters most. The account leaves every group before it is moved out of
the people, so that a former employee keeps no access through a group.

`kafka:hr.events` → JSONata `mapping/hr-event.jsonata` (event checked, uid from
the e-mail) → for a leaver, `ldap` search of its groups → JSONata
`mapping/to-ldif.jsonata` → `ldif` → each result checked.

## Files

Under `src/main/resources`, one file per route, error handling configuration and REST contract, all loaded by `camel.main.routes-include-pattern = classpath:routes/*.camel.yaml`.

| file | what it holds |
|---|---|
| `routes/beans.camel.yaml` | beans: `ldapConnection`, `ldapEnvironment` |
| `routes/configuration-failures-go-to-the-caller.camel.yaml` | error handling `failures-go-to-the-caller`: Applying and parking handle none of their errors, so that the consuming route decides between retrying and parking. |
| `routes/configuration-provisioning-failures.camel.yaml` | error handling `provisioning-failures`: An event the directory refuses, or that is not well formed, is parked at once with the reason; a directory that cannot be reached is tried again wi... |
| `routes/route-apply-ldif.camel.yaml` | route `apply-ldif`: Applies the LDIF changes with a connection opened and authenticated again when the directory dropped it; the ldif component answers one result per ... |
| `routes/route-park-event.camel.yaml` | route `park-event`: Puts an HR event that could not be applied on the parked topic, as it came, with the reason and the LDIF that was tried, for the identity team to l... |
| `routes/route-provision-account.camel.yaml` | route `provision-account`: Turns each joiner, mover or leaver event of the HR system into the LDIF changes of the directory and applies them; a leaver is taken out of its gro... |
| `mapping/hr-event.jsonata` | JSONata mapping |
| `mapping/to-ldif.jsonata` | JSONata mapping |
| `application.properties` | configuration, every value overridable per environment |

## What each event does

| event | LDIF |
|---|---|
| `joiner` | `add` of an `inetOrgPerson` under `ldap.people-base`, with title, department and manager |
| `mover` | `modify`, `replace` of title, department and manager |
| `leaver` | for each group, `delete` of the member, or `replace` by `ldap.placeholder-member` when it is the last one; then `moddn` to `ldap.former-people-base` |

A `groupOfNames` must have at least one member, so removing its last member is
refused. Tested that way first, the leaver was moved out of the people but stayed
in `vpn-users`, the group it was the only member of — a former employee still on
the VPN. The placeholder member fixes it, since the leaver leaves the group and the group
stays valid.

## Error handling

| what happens | what the integration does |
|---|---|
| an event that is not `joiner`, `mover` or `leaver`, an e-mail that is not one, a joiner without a name | parked at once with the reason |
| the directory refuses a change (the account exists already…) | parked with the result of each change |
| the directory cannot be reached | tried again `ldap.max-redeliveries` times, then parked |
| the directory restarted | the next event opens and authenticates the connection again |

Tested against OpenLDAP with a joiner, a mover, the same joiner again, an unknown
event type, a leaver in two groups — one of which it was the only member of —
then the directory paused, and the directory restarted.

## Things worth knowing

- The `ldif` component answers one result per change — `success`, or the error —
  instead of failing, so the route checks each. An `add` refused because the entry
  exists comes back with an empty result.
- It neither connects nor binds. The route opens and authenticates the connection
  before each use, which also reconnects after a restart of the directory.
- `camel-quarkus-ldif` does not bring the network layer of the Apache LDAP API,
  so the project adds `api-ldap-net-mina` and `api-ldap-codec-standalone`.
- In Groovy, `'false' as boolean` is `true`, which is why the TLS flag is read with
  `.toBoolean()`.
- The uid is the local part of the e-mail address; a company that builds uids
  otherwise changes it in `hr-event.jsonata`.

## Deploying on RMIA Platform

See [How to use](How-to-use). Run a single replica, so that the events of one
person are applied in order.
