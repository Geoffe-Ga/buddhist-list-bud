fix(docker): bind MongoDB to loopback and require authentication

MongoDB was published on every host interface with authentication
disabled. On a laptop with the macOS firewall off, that is an open,
writable database on every network the machine joins. `restart:
unless-stopped` made it recurring rather than one-off: Docker Desktop
starts on demand, and the container came back with it.

Changes:

* Bind the published port to 127.0.0.1. The `ports:` block is kept
  rather than deleted because the app runs on the host, not in compose
  (uvicorn, seed_db.py and the test suite all dial localhost:27017).
* Run mongod with --auth. MONGO_INITDB_ROOT_* alone is not enough: those
  variables apply only to an empty data directory, and the existing
  buddhist-list-bud_mongo_data volume is already initialised.
* Add scripts/mongo_init_auth.sh, which creates the root user through
  MongoDB's localhost exception and then a least-privilege app user with
  readWrite scoped to buddhist_dhammas only. Idempotent. The existing
  volume was upgraded in place, so no data was dumped or restored.
* Load credentials from a gitignored .env. backend/app/db.py and the
  root-level scripts now call load_dotenv(); real environment variables
  still win, so CI (which sets MONGO_URI explicitly and runs an
  auth-less service container) is unaffected.
* Replace the hardcoded mongodb://localhost:27017 in three backend tests
  with MONGO_URI so they work against an authenticated server.
* Change restart: unless-stopped to restart: "no". A local dev database
  should not resurrect itself for months without anyone asking.
* Add .secrets.baseline. .pre-commit-config.yaml has always referenced
  it, but the file was never committed, so the detect-secrets hook could
  not run at all.

Regression cover: tests/test_docker_compose_security.py parses the
compose file and fails if a published port lacks a loopback prefix, if
--auth is missing, or if a credential is hardcoded. It also fails if the
ports block disappears entirely, which would otherwise make the
parametrised check pass vacuously. Each of those four mutations was
applied and observed red before being reverted.

Verified against the running container: PortBindings HostIp is
127.0.0.1, netstat shows 127.0.0.1.27017 rather than *.27017,
getCmdLineOpts reports security.authorization enabled, anonymous reads
and writes are refused, the app user reads its own database and is
denied admin and config, and the API serves 22 lists and 119 dhammas end
to end. All 39 tests pass at 91.95% coverage.

pre-commit was run manually over the staged set. black, mypy, vulture,
interrogate, bandit and tryceratops fail identically on pristine main
(broken version pins, and a vulture path pointing at a directory this
repo does not contain), so they are pre-existing and out of scope here.
ruff was the only hook this branch regressed, and it is fixed. Filed
separately as a tooling issue.

Closes #9
