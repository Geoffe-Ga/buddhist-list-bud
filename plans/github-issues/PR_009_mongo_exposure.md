## Summary

MongoDB was published on **every host interface with authentication
disabled**. With the macOS application firewall off, that is an open,
writable database on every network this laptop joins — and `restart:
unless-stopped` meant it returned on its own each time Docker Desktop
started on demand.

This binds the port to loopback, turns on authentication with a
least-privilege application user, and adds a test that fails if either
protection is removed.

Closes #9

## Verification against the running container

Everything below was run, not inferred.

| Check | Before | After |
|---|---|---|
| `docker inspect … .HostConfig.PortBindings` | `HostIp: ""` (0.0.0.0) | `HostIp: "127.0.0.1"` |
| `netstat -an -p tcp \| grep 27017` | `*.27017` (tcp46) | `127.0.0.1.27017` (tcp4) |
| `getCmdLineOpts` | `{net:{bindIp:"*"}}`, no authorization | `security.authorization: enabled` |
| `RestartPolicy` | `unless-stopped` | `no` |

Authentication behaviour, via pymongo from the host:

```
Anonymous:  read  buddhist_dhammas.dhammas  -> REFUSED (Unauthorized)
Anonymous:  write buddhist_dhammas          -> REFUSED (Unauthorized)
Anonymous:  listDatabases                   -> REFUSED (Unauthorized)
App user:   read  buddhist_dhammas.dhammas  -> 119
App user:   read  buddhist_dhammas.lists    -> 22
App user:   read  admin.system.users        -> REFUSED (Unauthorized)
App user:   write config                    -> REFUSED (Unauthorized)
App user:   listDatabases                   -> ['buddhist_dhammas'] only
```

End to end, not just config: `uvicorn backend.app.main:app` serves
`/api/health`, `/api/lists` (22 lists) and `/api/search` against the
authenticated connection. `validate_db.py` passes all 12 integrity
checks. The full suite is 39 passed at 91.95% coverage.

## The regression test is not vacuous

`tests/test_docker_compose_security.py` asserts on the **parsed** compose
document, not on a grep of the text. Each mutation below was applied,
observed red, and reverted:

| Mutation | Result |
|---|---|
| Remove the `127.0.0.1:` prefix | ✗ `test_published_ports_bind_loopback_only` |
| Remove `--auth` | ✗ `test_mongodb_requires_authentication` |
| Hardcode a password | ✗ `test_mongodb_credentials_are_not_hardcoded` |
| Delete the `ports:` block entirely | ✗ `test_at_least_one_port_is_published` |

The fourth matters: without that guard, deleting the ports block would
leave the parametrised test with an empty parameter set, and it would
report success while checking nothing.

## Decisions worth reviewing

**The `ports:` block is kept, bound to loopback, rather than deleted.**
The work order suggested removing it if only other containers talk to
Mongo. They do not — compose defines a single service, and the app runs
on the host: `uvicorn`, `seed_db.py`, `validate_db.py` and the tests all
dial `localhost:27017`. Deleting the block would break the app.

**Users created in place, not via dump and restore.** `MONGO_INITDB_*`
applies only to an empty data directory, and `buddhist-list-bud_mongo_data`
was initialised in February. `scripts/mongo_init_auth.sh` creates the root
user through MongoDB's localhost exception, then a `readWrite` user scoped
to `buddhist_dhammas`. No dump, no volume recreation, no data touched —
still 22 lists and 119 dhammas afterwards. The compose file also sets
`MONGO_INITDB_ROOT_*` so a fresh volume gets a root user automatically.

**`restart: unless-stopped` → `restart: "no"`.** This is what turned a
one-off `compose up` into a service that came back for six months. A local
dev database should be started deliberately.

**`.env` loading was added.** Nothing outside `generate_essays.py` read
`.env` before, so credentials in `MONGO_URI` would have been ignored.
`load_dotenv()` now runs in `backend/app/db.py` and the root scripts. Real
environment variables take precedence, so CI — which sets `MONGO_URI`
explicitly against an auth-less service container — is unaffected.

**`.secrets.baseline` is added.** `.pre-commit-config.yaml` has always
pointed detect-secrets at this file, but it was never committed, so the
hook errored out and the "no committed credentials" guard never ran. It
now passes. Its single entry is the placeholder URI in `.env.example`.

## Also fixed: a CVE that was blocking CI

`pip-audit` failed on `pytest` 8.4.2 (PYSEC-2026-1845, fixed in 9.0.3),
and `requirements.txt` capped pytest at `<9` — so the advisory could not
be resolved without raising the ceiling. Upgraded rather than suppressed:
`pytest>=9.0.3,<10`, and `pytest-asyncio>=1.4,<2` alongside it, because
the 0.x line declares `pytest<9`.

`pip check` reports no broken requirements, all 39 tests pass at 91.95%
under pytest 9.1.1, and `pip-audit -r requirements.txt` is clean. This is
unrelated to the Mongo exposure, but CI could not go green without it.

## Not fixed here

`black`, `mypy`, `vulture`, `interrogate`, `bandit` and `tryceratops` fail
on pristine `main` exactly as they do here — `vulture` is pointed at
`start_green_stay_green/`, which this repo does not contain; `mypy`'s
`types-all` depends on the yanked `types-pkg-resources`; `black` is pinned
below the `py313` target in `pyproject.toml`; `interrogate`'s pin crashes
on Python 3.13. `ruff` was the only hook this branch regressed, and it is
fixed. The rest belongs in its own PR.

## Host-level items for the machine owner

Outside this repo, but not to be forgotten: the macOS application firewall
is disabled, and `/Library/LaunchDaemons/com.docker.socket.plist` starts
Docker Desktop on demand — which is how the container returned without
anyone starting it.

## Note on exposure

No evidence of compromise: expected databases only, no ransom collection,
`connections.rejected == 0`. But Docker NATs host traffic through
`192.168.65.1`, so a LAN connection is indistinguishable from the app's own
in the logs. Absence of damage is confirmed; absence of access cannot be
proven. Treat anything sensitive in that database as possibly disclosed if
this laptop has been on untrusted wifi since February.
