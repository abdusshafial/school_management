#!/usr/bin/env bash
set -euo pipefail
umask 077

: "${BACKUP_DIR:?Set BACKUP_DIR}"
: "${PG_SERVICE:?Set PG_SERVICE}"
: "${AGE_RECIPIENT:?Set AGE_RECIPIENT to the public age recipient}"

if [[ ! -d "$BACKUP_DIR" || ! -w "$BACKUP_DIR" ]]; then
    printf 'Backup directory must exist and be writable.\n' >&2
    exit 1
fi

stamp=$(date -u +%Y%m%dT%H%M%SZ)
temporary=$(mktemp "${BACKUP_DIR%/}/.school-${stamp}.XXXXXX")
trap 'rm -f -- "$temporary"' EXIT

pg_dump --dbname="service=$PG_SERVICE" --format=custom     | age --encrypt --recipient "$AGE_RECIPIENT" > "$temporary"

filename=${temporary##*/}
backup="${BACKUP_DIR%/}/${filename#.}.dump.age"
mv -- "$temporary" "$backup"
trap - EXIT
printf 'Encrypted backup saved to %s\n' "$backup"
