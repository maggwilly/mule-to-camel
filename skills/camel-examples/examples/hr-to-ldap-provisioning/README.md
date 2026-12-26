# hr-to-ldap-provisioning

Applies the joiner, mover and leaver events of the HR system to the LDAP
directory. A joiner gets an account, a mover gets its title, department and
manager changed, a leaver is taken out of its groups and moved to the former
people — never deleted.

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

| property | default | what it is |
|---|---|---|
| `ldap.host` / `ldap.port` / `LDAP_BIND_PASSWORD` | `ldap.example.internal` / `636` | directory and provisioning account |
| `ldap.former-people-base` | `ou=former-people,…` | where leavers go |
| `ldap.placeholder-member` | `cn=no-members,ou=groups,…` | member left in a group whose last member leaves |

The full documentation is in the wiki of this repository, on the pages Home,
How to use and Enterprise use cases.
