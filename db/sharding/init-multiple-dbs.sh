#!/bin/bash
# ============================================================================
# Скрипт ініціалізації кількох баз даних на одному вузлі PostgreSQL
# ============================================================================

set -e
set -u

function create_database() {
    local database=$1
    echo "Creating database '$database'"
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<-EOSQL
        SELECT 'CREATE DATABASE $database'
        WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$database')\gexec
EOSQL
}

function apply_schema() {
    local database=$1
    echo "Applying schema to database '$database'"
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$database" -f /docker-entrypoint-initdb.d/02-schema.sql
}

if [ -n "$POSTGRES_MULTIPLE_DATABASES" ]; then
    echo "Multiple database creation requested: $POSTGRES_MULTIPLE_DATABASES"
    for db in $(echo $POSTGRES_MULTIPLE_DATABASES | tr ',' ' '); do
        create_database $db
        apply_schema $db
    done
    echo "Multiple databases created successfully"
fi
