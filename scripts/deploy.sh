#!/usr/bin/env bash
# Deploy commit đang checkout lên server production. Xem docs/deploy.md.
# Workflow Deploy gọi script này sau khi đã git fetch + git checkout --detach <sha>.
# Chạy tay trên server:
#   git fetch --prune origin && git checkout --detach origin/main && scripts/deploy.sh
#
# Đọc từ .env: ODOO_DB (database cần update module), COMPOSE_FILE (gồm docker-compose.prod.yml),
# ODOO_HTTP_PORT, PORTAL_HTTP_PORT, BACKUP_KEEP (số bản backup giữ lại cho ODOO_DB, mặc định 14).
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
portal_port=$(env_value PORTAL_HTTP_PORT 3000)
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
    echo "Odoo is left stopped. To recover: git checkout --detach <previous commit>," >&2
    echo "docker compose up -d odoo, scripts/restore.sh <backup dir> $db, scripts/deploy.sh" >&2
    exit 1
  fi
else
  echo "==> Database $db does not exist yet, skipping backup and module update."
  echo "    Create it through an SSH tunnel (docs/deploy.md), then install the modules from Apps."
fi

# Portal cần portal/backend/.env (scripts/setup_portal.py tạo, sau khi đã có database). Chưa có thì
# không chạy portal, thay vì để container khởi động lại liên tục.
portal=1
if [ ! -f portal/backend/.env ]; then
  portal=0
  echo "==> portal/backend/.env is missing: portal will NOT run. Create it with scripts/setup_portal.py --db $db"
fi
docker compose up -d --remove-orphans --scale portal="$portal"
# Compose không tự tạo lại Caddy khi chỉ nội dung Caddyfile.prod đổi.
docker compose up -d --no-deps --force-recreate caddy

wait_healthy() {
  # wait_healthy <service> <url>
  echo "==> Waiting for $1"
  for _ in $(seq 1 60); do
    if curl -fsS "$2" >/dev/null 2>&1; then
      echo "==> $1 is healthy"
      return 0
    fi
    sleep 2
  done
  echo "$1 did not become healthy in 120s" >&2
  docker compose logs --tail=100 "$1" >&2
  return 1
}

wait_healthy odoo "http://127.0.0.1:${port}/web/health"
[ "$portal" = 0 ] || wait_healthy portal "http://127.0.0.1:${portal_port}/api/health"

# Mỗi lần build lại portal để lại một image cũ không tên, dọn để không đầy đĩa.
docker image prune -f --filter label=com.docker.compose.service=portal \
  --filter "label=com.docker.compose.project=$(env_value COMPOSE_PROJECT_NAME is336-r11-g10)" >/dev/null
echo "==> Deployed $(git rev-parse --short HEAD)"
