#!/bin/bash
# ============================================================================
# Orchestration Script - Запускає міграції та скрипти реплікації
# ============================================================================
# Цей файл копіюється в /docker-entrypoint-initdb.d/ і виконується автоматично
# при ініціалізації PostgreSQL контейнера
# ============================================================================

set -e

echo "=============================================="
echo "Starting database initialization..."
echo "=============================================="

# Виконуємо міграції
if [ -d "/docker-entrypoint-migrations" ]; then
    echo "Running migrations..."
    for f in /docker-entrypoint-migrations/*.sql; do
        if [ -f "$f" ]; then
            echo "Executing migration: $f"
            psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f "$f"
        fi
    done
    echo "Migrations completed."
else
    echo "No migrations directory found."
fi

# Виконуємо скрипти реплікації
if [ -d "/docker-entrypoint-replications" ]; then
    echo "Running replication scripts..."
    
    # Спочатку виконуємо shell скрипти
    for f in /docker-entrypoint-replications/*.sh; do
        if [ -f "$f" ]; then
            echo "Executing shell script: $f"
            chmod +x "$f"
            bash "$f"
        fi
    done
    
    # Потім виконуємо SQL скрипти
    for f in /docker-entrypoint-replications/*.sql; do
        if [ -f "$f" ]; then
            echo "Executing SQL script: $f"
            psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f "$f"
        fi
    done
    
    echo "Replication scripts completed."
else
    echo "No replications directory found."
fi

echo "=============================================="
echo "Database initialization completed!"
echo "=============================================="
