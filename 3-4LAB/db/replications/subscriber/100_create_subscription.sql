-- ============================================================================
-- Створення підписки для логічної реплікації на Subscriber (Slave)
-- ============================================================================

-- Чекаємо поки master буде доступний і підписуємося на публікацію
-- Підключення до master через Docker мережу (postgres - ім'я сервісу)

-- Видаляємо існуючу підписку якщо є (для чистого перезапуску)
DROP SUBSCRIPTION IF EXISTS travel_planner_sub;

-- Створюємо підписку на публікацію з master сервера
-- copy_data = true означає, що початкові дані будуть скопійовані
CREATE SUBSCRIPTION travel_planner_sub
    CONNECTION 'host=postgres port=5432 dbname=traveler_db user=replicator password=replicator_password'
    PUBLICATION travel_planner_pub
    WITH (
        copy_data = true,
        create_slot = true,
        enabled = true
    );

-- Перевірка створення підписки
SELECT * FROM pg_subscription;
