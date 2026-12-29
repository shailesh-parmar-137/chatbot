#!/usr/bin/env bash
# Private PostgreSQL 18 for local development. Never administer the system cluster.
set -euo pipefail
umask 077
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
base="$root/storage/postgres18"
data="$base/data"
bin=/usr/lib/postgresql/18/bin
port=55432
db=chatbot_db
owner="$(id -un)"
package=postgresql-18-pgvector
ext="$base/pgvector/usr"
unset PGHOST PGHOSTADDR PGPORT PGDATABASE PGUSER PGSERVICE PGSERVICEFILE PGOPTIONS PGPASSWORD PGPASSFILE
export PGCONNECT_TIMEOUT=5

die() { printf '%s\n' "$1" >&2; exit 1; }
[[ $EUID -ne 0 ]] || die 'Run as your normal Linux user.'
[[ -x "$bin/pg_ctl" ]] || die 'PostgreSQL 18 server binaries are required.'
[[ "$base" != *"'"* && "$base" != *:* && "$base" != *,* && "$base" != *\\* ]] || die 'Choose a simpler path for the checkout.'
(( ${#base} < 90 )) || die 'Checkout path too long for a PostgreSQL Unix socket.'
ctl() { "$bin/pg_ctl" -D "$data" "$@"; }
sql() {
    "$bin/psql" -X -w -v ON_ERROR_STOP=1 -h "$base" -p "$port" -U "$owner" -d "$@"
}
prepare() {
    mkdir -p "$base/packages"
    chmod 700 "$base"
    if [[ ! -f "$ext/share/postgresql/18/extension/vector.control" || ! -f "$ext/lib/postgresql/18/lib/vector.so" ]]; then
        (cd "$base/packages" && apt-get download "$package")
        dpkg-deb -x "$base"/packages/postgresql-18-pgvector_*.deb "$base/pgvector"
    fi
    # Resolve the Ubuntu module via this instance's private dynamic_library_path.
    sed -i 's|\$libdir/vector|vector|' "$ext/share/postgresql/18/extension/vector.control"
    if [[ ! -f "$data/PG_VERSION" ]]; then
        "$bin/initdb" -D "$data" --encoding=UTF8 --locale=C.UTF-8 --auth-local=peer --auth-host=reject
    fi
    [[ "$(cat "$data/PG_VERSION")" == 18 ]] || die 'Incompatible local cluster.'
    cat > "$base/local.conf" <<CONFIG
listen_addresses = ''
port = $port
unix_socket_directories = '$base'
unix_socket_permissions = 0700
extension_control_path = '$ext/share/postgresql/18:\$system'
dynamic_library_path = '$ext/lib/postgresql/18/lib:\$libdir'
CONFIG
    if ! grep -qxF "include = '../local.conf'" "$data/postgresql.conf"; then
        printf "\ninclude = '../local.conf'\n" >> "$data/postgresql.conf"
    fi
}
start_local() {
    [[ -f "$base/local.conf" && -f "$data/PG_VERSION" ]] || die 'Run setup first.'
    if ! ctl status >/dev/null 2>&1; then
        ctl -w -l "$base/server.log" start
    fi
    [[ "$(sql postgres -Atc "SHOW data_directory")" == "$data" ]] || die 'Unexpected server.'
}
migrate() {
    start_local
    [[ "$owner" =~ ^[a-zA-Z_][a-zA-Z0-9_-]*$ ]] || die 'Unsupported local username.'
    sql "$db" -f "$root/migrations/001_catalog.sql"
    sql "$db" -f "$root/migrations/002_profiles.sql"
    sql "$db" -f "$root/migrations/003_sync_reports.sql"
    sql "$db" -f "$root/migrations/004_passages.sql"
    sql "$db" -f "$root/migrations/005_reindex.sql"
    sql "$db" -f "$root/migrations/006_privacy.sql"
    sql "$db" -f "$root/migrations/007_sections.sql"
    sql "$db" -f "$root/migrations/008_product_media.sql"
    (cd "$root" && .venv/bin/python -m app.manage_project bootstrap)
    # Apply peer mappings only inside this project's private cluster.
    for role in chatbot_reader chatbot_importer; do
        mapping="chatbot_local $owner $role"
        if ! grep -qxF "$mapping" "$data/pg_ident.conf"; then
            printf '\n%s\n' "$mapping" >> "$data/pg_ident.conf"
        fi
    done
    rule="local chatbot_db chatbot_reader,chatbot_importer peer map=chatbot_local"
    if ! grep -qxF "$rule" "$data/pg_hba.conf"; then
        sed -i "1i$rule" "$data/pg_hba.conf"
    fi
    ctl reload
}
verify() {
    sql "$db" <<'SQL'
SELECT current_database(), current_setting('port') AS socket_port,
       current_setting('listen_addresses') = '' AS socket_only,
       extversion AS pgvector FROM pg_extension WHERE extname = 'vector';
WITH examples(label, embedding) AS (
    VALUES ('vanilla', '[1,0,0]'::vector), ('choco', '[0,1,0]'::vector)
)
SELECT label AS closest FROM examples ORDER BY embedding <=> '[1,0,0]'::vector LIMIT 1;
SQL
    [[ "$(sql "$db" -Atc "SELECT ('[1,0]'::vector <=> '[0,1]'::vector) = 1 AND current_setting('listen_addresses') = ''")" == t ]] || die 'Local verification failed.'
}
case "${1:-}" in
    setup)
        prepare
        start_local
        if [[ "$(sql postgres -Atc "SELECT count(*) FROM pg_database WHERE datname='chatbot_db'")" == 0 ]]; then
            sql postgres -c "CREATE DATABASE chatbot_db"
        fi
        sql "$db" -c 'CREATE EXTENSION IF NOT EXISTS vector'
        migrate
        verify
        ;;
    start) start_local; verify ;;
    migrate) migrate ;;
    status) ctl status ;;
    verify) verify ;;
    psql) shift; sql "$db" "$@" ;;
    stop) ctl -w stop -m fast ;;
    *) die 'Usage: scripts/local-postgres.sh {setup|start|migrate|status|verify|psql|stop}' ;;
esac
