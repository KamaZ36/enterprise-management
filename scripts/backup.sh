#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

ENV_FILE="${ENV_FILE:-$ROOT/.env.prod}"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT/docker-compose.prod.yml}"
BACKUP_DIR="${BACKUP_DIR:-$ROOT/backups}"
BACKUP_KEEP="${BACKUP_KEEP:-14}"
BACKUP_ENV_FILE="${BACKUP_ENV_FILE:-$ROOT/.backup.env}"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Нет файла настроек: $ENV_FILE" >&2
  exit 1
fi

if [[ -f "$BACKUP_ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  . "$BACKUP_ENV_FILE"
  set +a
fi

S3_ENDPOINT="${S3_ENDPOINT:-}"
S3_REGION="${S3_REGION:-}"
S3_BUCKET="${S3_BUCKET:-}"
S3_PREFIX="${S3_PREFIX:-myasnaya-derevnya/prod}"
S3_KEEP_DAYS="${S3_KEEP_DAYS:-30}"
BACKUP_S3_MEDIA="${BACKUP_S3_MEDIA:-false}"

compose() {
  docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"
}

running="$(compose ps --status running --services 2>/dev/null || true)"
for service in postgres backend; do
  if ! grep -qx "$service" <<<"$running"; then
    echo "Сервис $service не запущен — сначала выполните scripts/prod.sh up" >&2
    exit 1
  fi
done

mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y%m%d-%H%M%S)"
DB_FILE="$BACKUP_DIR/db-$STAMP.sql.gz"
MEDIA_FILE="$BACKUP_DIR/media-$STAMP.tgz"

echo "Дамп базы..."
if ! compose exec -T postgres sh -c \
  'pg_dump --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --clean --if-exists' \
  | gzip >"$DB_FILE"; then
  echo "Дамп базы не удался" >&2
  rm -f "$DB_FILE" "$MEDIA_FILE"
  exit 1
fi

echo "Архив медиа..."
if ! compose exec -T backend tar -czf - -C /app media >"$MEDIA_FILE"; then
  echo "Архив медиа не удался" >&2
  rm -f "$DB_FILE" "$MEDIA_FILE"
  exit 1
fi

for file in "$DB_FILE" "$MEDIA_FILE"; do
  if [[ ! -s "$file" ]]; then
    echo "Бэкап не удался: пустой файл $file" >&2
    rm -f "$DB_FILE" "$MEDIA_FILE"
    exit 1
  fi
done

prune() {
  local pattern="$1"
  mapfile -t old < <(
    ls -1t "$BACKUP_DIR"/$pattern 2>/dev/null \
      | tail -n "+$((BACKUP_KEEP + 1))" || true
  )
  if (( ${#old[@]} > 0 )); then
    rm -f "${old[@]}"
  fi
}
prune 'db-*.sql.gz'
prune 'media-*.tgz'

if [[ -n "$S3_BUCKET" ]]; then
  if [[ -z "$S3_ENDPOINT" || -z "$S3_REGION" ]]; then
    echo "Для загрузки в S3 нужны S3_ENDPOINT и S3_REGION" >&2
    exit 1
  fi
  for required in AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY; do
    if [[ -z "${!required:-}" ]]; then
      echo "Для загрузки в S3 нужна переменная $required" >&2
      exit 1
    fi
  done
  if ! command -v aws >/dev/null 2>&1; then
    echo "AWS CLI не установлен — загрузка в S3 невозможна" >&2
    exit 1
  fi

  export AWS_DEFAULT_REGION="$S3_REGION"
  aws_args=(--endpoint-url "$S3_ENDPOINT" --region "$S3_REGION")
  prefix="${S3_PREFIX%/}"

  upload_to_s3() {
    local file="$1"
    local key="$2"

    echo "Загрузка в S3: $key..."
    if ! aws "${aws_args[@]}" s3 cp "$file" "s3://$S3_BUCKET/$key" --only-show-errors; then
      echo "Не удалось загрузить файл в S3: $file" >&2
      exit 1
    fi
  }

  db_key="$prefix/$(basename "$DB_FILE")"
  upload_to_s3 "$DB_FILE" "$db_key"

  if [[ "$BACKUP_S3_MEDIA" == "true" ]]; then
    media_key="$prefix/$(basename "$MEDIA_FILE")"
    upload_to_s3 "$MEDIA_FILE" "$media_key"
  fi

  echo "Очистка старых копий в S3 (старше $S3_KEEP_DAYS дней)..."
  if ! list_json="$(
    aws "${aws_args[@]}" s3api list-objects-v2 \
      --bucket "$S3_BUCKET" \
      --prefix "$prefix/" \
      --output json
  )"; then
    echo "Не удалось получить список объектов в S3" >&2
    exit 1
  fi

  mapfile -t old_keys < <(
    printf '%s' "$list_json" | python3 -c '
import datetime
import json
import sys

keep_days = int(sys.argv[1])
cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(
    days=keep_days
)
data = json.load(sys.stdin)
for item in data.get("Contents", []):
    modified = datetime.datetime.fromisoformat(
        item["LastModified"].replace("Z", "+00:00")
    )
    if modified < cutoff:
        print(item["Key"])
' "$S3_KEEP_DAYS"
  )

  if (( ${#old_keys[@]} > 0 )); then
    for key in "${old_keys[@]}"; do
      if [[ -z "$key" ]]; then
        continue
      fi

      echo "Удаление старой копии S3: $key"
      if ! aws "${aws_args[@]}" s3 rm "s3://$S3_BUCKET/$key" --only-show-errors; then
        echo "Не удалось удалить старую копию из S3: $key" >&2
        exit 1
      fi
    done
  fi

  printf 'Бэкап готов:\n  %s (%s)\n  %s (%s)\n  S3: s3://%s/%s\n' \
    "$DB_FILE" "$(du -h "$DB_FILE" | cut -f1)" \
    "$MEDIA_FILE" "$(du -h "$MEDIA_FILE" | cut -f1)" \
    "$S3_BUCKET" "$db_key"
else
  printf 'Бэкап готов:\n  %s (%s)\n  %s (%s)\n' \
    "$DB_FILE" "$(du -h "$DB_FILE" | cut -f1)" \
    "$MEDIA_FILE" "$(du -h "$MEDIA_FILE" | cut -f1)"
fi
