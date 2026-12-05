#!/usr/bin/env bash
# Deploy commit đang checkout lên server production. Xem docs/deploy.md.
# Workflow Deploy gọi script này sau khi đã git fetch + git checkout --detach <sha>.
# Chạy tay trên server:
#   git fetch --prune origin && git checkout --detach origin/main && scripts/deploy.sh
#
# Đọc từ .env: ODOO_DB (database cần update module), COMPOSE_FILE (gồm docker-compose.prod.yml),
# ODOO_HTTP_PORT, BACKUP_KEEP (số bản backup giữ lại cho ODOO_DB, mặc định 14).
set -euo pipefail

cd "$(dirname "$0")/.."

env_value() {
  # Đọc một biến từ .env mà không source cả file.
  local v
  v=$(grep -E "^$1=" .env | tail -n 1 | cut -d= -f2- || true)
  printf '%s' "${v:-${2:-}}"
}

[ -f .env ] || { echo "Missing .env" >&2; exit 1; }
[ -f config/odoo.conf ] || { echo "Missing config/odoo.conf" >&2; exit 1; }

db=${ODOO_DB:-$(env_value ODOO_DB)}
port=$(env_value ODOO_HTTP_PORT 8069)
keep=$(env_value BACKUP_KEEP 14)
if [ -z "$db" ] || ! [[ $db =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]*$ ]]; then
  echo "Set a valid ODOO_DB in .env" >&2
  exit 1
fi
case "$(env_value COMPOSE_FILE)" in
  *docker-compose.prod.yml*) ;;
  *) echo "COMPOSE_FILE in .env must include docker-compose.prod.yml" >&2; exit 1 ;;
esac

echo "==> Deploying $(git rev-parse --short HEAD) to database $db"
git submodule sync --recursive
git submodule update --init --recursive

docker compose pull --quiet
docker compose up -d --wait db

# $db đã qua regex ở trên, không chứa dấu nháy.
db_exists=$(docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d postgres -tAc "$1"' \
  _ "SELECT 1 FROM pg_database WHERE datname = '$db'" </dev/null | tr -d '[:space:]')

if [ "$db_exists" = 1 ]; then
  # backup.sh cần container odoo đang chạy để chép filestore.
  docker compose up -d odoo
  echo "==> Backing up $db"
  scripts/backup.sh "$db"
  # Giữ $keep bản mới nhất của database này.
  ls -1d backups/"${db}"_* 2>/dev/null | sort | head -n "-$keep" | xargs -r rm -rf --

  modules=$(python3 scripts/ci/list_modules.py)
  echo "==> Updating modules: $modules"
  docker compose stop odoo
  if ! docker compose run --rm --no-deps -T odoo \
      odoo -c /etc/odoo/odoo.conf -d "$db" -u "$modules" --stop-after-init --log-level=warn; then
    echo "Module update failed. Latest backup: $(ls -1d backups/"${db}"_* | sort | tail -n 1)" >&2
    echo "Odoo is left stopped. Restore with: scripts/restore.sh <backup dir> $db," >&2
    echo "check out the previous commit, then run scripts/deploy.sh again." >&2
    exit 1
  fi
else
  echo "==> Database $db does not exist yet, skipping backup and module update."
  echo "    Create it through an SSH tunnel (docs/deploy.md), then install the modules from Apps."
fi

docker compose up -d --remove-orphans

echo "==> Waiting for Odoo"
for _ in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:${port}/web/health" >/dev/null 2>&1; then
    echo "==> Deployed $(git rev-parse --short HEAD), Odoo is healthy"
    exit 0
  fi
  sleep 2
done
echo "Odoo did not become healthy in 120s" >&2
docker compose logs --tail=100 odoo >&2
exit 1
