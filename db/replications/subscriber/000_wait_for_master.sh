#!/bin/bash
# ============================================================================
# Очікування готовності Master сервера перед створенням підписки
# ============================================================================

echo "Waiting for master (postgres) to be ready..."

# Максимальна кількість спроб
MAX_RETRIES=30
RETRY_COUNT=0

# Чекаємо поки master буде доступний
while [ $RETRY_COUNT -lt $MAX_RETRIES ]; do
    if PGPASSWORD=replicator_password psql -h postgres -p 5432 -U replicator -d traveler_db -c "SELECT 1" > /dev/null 2>&1; then
        echo "Master is ready!"
        
        # Додатково перевіряємо чи існує публікація
        if PGPASSWORD=replicator_password psql -h postgres -p 5432 -U replicator -d traveler_db -c "SELECT * FROM pg_publication WHERE pubname = 'travel_planner_pub'" | grep -q "travel_planner_pub"; then
            echo "Publication exists on master. Proceeding with subscription setup..."
            exit 0
        else
            echo "Publication not yet created. Waiting..."
        fi
    fi
    
    RETRY_COUNT=$((RETRY_COUNT + 1))
    echo "Attempt $RETRY_COUNT/$MAX_RETRIES - Master not ready yet. Retrying in 2 seconds..."
    sleep 2
done

echo "ERROR: Master not available after $MAX_RETRIES attempts"
exit 1
