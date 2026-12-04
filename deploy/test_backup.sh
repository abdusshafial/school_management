#!/usr/bin/env bash
set -euo pipefail

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
fixture=$(mktemp -d)
export BACKUP_DIR="$fixture/output"
export PG_SERVICE=school_test
export AGE_RECIPIENT=test-recipient
export PATH="$fixture/bin:$PATH"
mkdir -- "$BACKUP_DIR" "$fixture/bin"

cleanup() {
    rm -f -- "$fixture/bin/pg_dump" "$fixture/bin/age" "$fixture/first" "$BACKUP_DIR"/*.dump.age
    rmdir -- "$BACKUP_DIR" "$fixture/bin" "$fixture"
}
trap cleanup EXIT

cat > "$fixture/bin/pg_dump" <<'MOCK'
#!/usr/bin/env bash
set -eu
[[ $1 == --dbname=service=school_test && $2 == --format=custom ]]
printf 'dump-content'
exit "${FAIL_DUMP:-0}"
MOCK

cat > "$fixture/bin/age" <<'MOCK'
#!/usr/bin/env bash
set -eu
[[ $1 == --encrypt && $2 == --recipient && $3 == test-recipient ]]
printf 'encrypted:'
cat
exit "${FAIL_ENCRYPT:-0}"
MOCK

chmod +x -- "$fixture/bin/pg_dump" "$fixture/bin/age"
bash "$here/backup.sh"
shopt -s nullglob dotglob
files=("$BACKUP_DIR"/*)
[[ ${#files[@]} -eq 1 && ${files[0]} == *.dump.age ]]
printf 'encrypted:dump-content' > "$fixture/first"
cmp -- "$fixture/first" "${files[0]}"

must_fail_without_replacing_backup() {
    if env "$1=1" bash "$here/backup.sh"; then
        printf 'Backup unexpectedly succeeded with %s enabled\n' "$1" >&2
        return 1
    fi
    local files=("$BACKUP_DIR"/*)
    [[ ${#files[@]} -eq 1 ]]
    cmp -- "$fixture/first" "${files[0]}"
}

must_fail_without_replacing_backup FAIL_DUMP
must_fail_without_replacing_backup FAIL_ENCRYPT
printf 'Backup smoke test passed.\n'
