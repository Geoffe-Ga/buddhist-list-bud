#!/usr/bin/env bash
# scripts/mongo_init_auth.sh - Create MongoDB users on an existing data volume.
# Usage: ./scripts/mongo_init_auth.sh [--help]
#
# MONGO_INITDB_ROOT_USERNAME/PASSWORD are honoured by the mongo image only when
# the data directory is empty. The buddhist-list-bud_mongo_data volume was
# initialised without auth, so the users have to be created once by hand.
#
# This uses MongoDB's localhost exception: on a server started with --auth but
# holding no users yet, a connection from inside the container may create the
# first user. After that the root credentials are required.
#
# Idempotent — safe to re-run. Reads credentials from .env.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
CONTAINER="buddhist-dhammas-mongo"

if [[ "${1:-}" == "--help" ]]; then
    sed -n '2,12p' "${BASH_SOURCE[0]}"
    exit 0
fi

cd "$PROJECT_ROOT"

if [[ ! -f .env ]]; then
    echo "Error: .env not found. Run: cp .env.example .env && edit it" >&2
    exit 2
fi

set -a
# shellcheck disable=SC1091  # .env is generated per-machine, not in the repo
source .env
set +a

for var in MONGO_ROOT_USERNAME MONGO_ROOT_PASSWORD MONGO_APP_USERNAME MONGO_APP_PASSWORD; do
    if [[ -z "${!var:-}" ]]; then
        echo "Error: $var is not set in .env" >&2
        exit 2
    fi
done

if ! docker ps --format '{{.Names}}' | grep -qx "$CONTAINER"; then
    echo "Error: container '$CONTAINER' is not running. Run: docker compose up -d" >&2
    exit 2
fi

# Passwords go through the container environment rather than argv so they do
# not show up in the container's process list.
mongo_eval() {
    docker exec -i \
        -e MONGO_ROOT_USERNAME -e MONGO_ROOT_PASSWORD \
        -e MONGO_APP_USERNAME -e MONGO_APP_PASSWORD \
        -e MONGO_DB="${MONGO_DB:-buddhist_dhammas}" \
        "$CONTAINER" mongosh --quiet "$@"
}

echo "=== Bootstrapping MongoDB authentication ==="

if mongo_eval --eval 'db.getSiblingDB("admin").auth(
        process.env.MONGO_ROOT_USERNAME, process.env.MONGO_ROOT_PASSWORD)' \
        >/dev/null 2>&1; then
    echo "✓ Root user already exists"
else
    echo "Creating root user via the localhost exception..."
    mongo_eval --eval '
        db.getSiblingDB("admin").createUser({
            user: process.env.MONGO_ROOT_USERNAME,
            pwd: process.env.MONGO_ROOT_PASSWORD,
            roles: [{ role: "root", db: "admin" }],
        });
        print("✓ Root user created");
    '
fi

echo "Creating or updating the least-privilege application user..."
mongo_eval \
    -u "$MONGO_ROOT_USERNAME" -p "$MONGO_ROOT_PASSWORD" \
    --authenticationDatabase admin \
    --eval '
        const appDb = db.getSiblingDB(process.env.MONGO_DB);
        const user = process.env.MONGO_APP_USERNAME;
        // readWrite on this database only — no access to admin, config, or
        // any other database, and no user-management rights.
        const roles = [{ role: "readWrite", db: process.env.MONGO_DB }];
        if (appDb.getUser(user)) {
            appDb.updateUser(user, { pwd: process.env.MONGO_APP_PASSWORD, roles });
            print("✓ Application user updated");
        } else {
            appDb.createUser({ user, pwd: process.env.MONGO_APP_PASSWORD, roles });
            print("✓ Application user created");
        }
    '

echo ""
echo "✓ Done. The app connects with MONGO_URI from .env."
