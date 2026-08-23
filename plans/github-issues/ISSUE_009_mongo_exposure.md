## Summary

`docker-compose.yml` publishes MongoDB on **every host interface** with
**authentication disabled**. On a laptop with the macOS application firewall
off, that is an open, writable database on every network the machine joins.

Reported by a session working in `creek-tools` after finding the container
running on a shared dev machine (work order:
`buddhist-list-bud-SECURITY-WORKORDER.md`).

**Severity:** high — remote data exposure.

## Evidence

From this repo's `docker-compose.yml`:

```yaml
ports:
  - "27017:27017"        # no interface prefix == 0.0.0.0
restart: unless-stopped  # returns every time Docker Desktop starts
# No auth for local dev — add MONGO_INITDB_ROOT_USERNAME/PASSWORD for production
```

From the running container (reported):

```
HostIp ""            -> 0.0.0.0
netstat              -> *.27017 LISTEN (v4+v6)
getCmdLineOpts       -> { net: { bindIp: '*' } }, no security.authorization
socketfilterfw       -> Firewall is disabled (State = 0)
```

`restart: unless-stopped` is what makes this recurring rather than a one-off:
Docker Desktop starts on demand whenever anything touches its socket, and the
container comes back with it.

## Impact

Any host on the same LAN could read and write `buddhist_dhammas` without
credentials. No evidence of compromise was found (expected databases only, no
ransom collection, `connections.rejected == 0`), but Docker NATs host-side
traffic through `192.168.65.1`, so a LAN connection is indistinguishable from
this app's own in the Mongo logs. Absence of damage is confirmed; absence of
access cannot be proven.

## Proposed fix

1. Bind the published port to loopback: `"127.0.0.1:27017:27017"`. The app runs
   on the host (uvicorn, `seed_db.py`, tests all use `mongodb://localhost:27017`),
   so the host port must stay — it just must not be world-published.
2. Enable authentication with a root user and a least-privilege app user scoped
   to `buddhist_dhammas`, credentials from a gitignored `.env`.
3. Add a unit test that parses the compose file and fails if any published port
   lacks a `127.0.0.1` prefix, or if auth is not enabled.
4. Change `restart: unless-stopped` to `restart: "no"` — a local dev database
   should not resurrect itself for months unasked.

## Acceptance criteria

- [ ] `docker inspect` shows `127.0.0.1` as `HostIp`
- [ ] `netstat -an -p tcp | grep 27017` shows `127.0.0.1.27017`, not `*.27017`
- [ ] Unauthenticated connections are refused; the app user succeeds and is
      scoped to `buddhist_dhammas`
- [ ] The app works end to end after the change (run it, do not just assert config)
- [ ] The regression test goes red when the loopback prefix is removed
- [ ] No credential committed; `.env` gitignored, `.env.example` has placeholders
