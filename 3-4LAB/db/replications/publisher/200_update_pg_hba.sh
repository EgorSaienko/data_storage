#!/bin/bash
# ============================================================================
# Оновлення pg_hba.conf для дозволу реплікації з репліки
# ============================================================================

echo "Configuring pg_hba.conf for replication access..."

# Додаємо дозвіл на підключення replicator з будь-якої адреси Docker мережі
cat >> "$PGDATA/pg_hba.conf" <<EOF

# Replication connections
host    replication     replicator      0.0.0.0/0               md5
host    all             replicator      0.0.0.0/0               md5
EOF

echo "pg_hba.conf updated successfully"

# Перезавантажуємо конфігурацію PostgreSQL
pg_ctl reload -D "$PGDATA"
