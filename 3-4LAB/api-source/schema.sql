-- ============================================================================
-- Travel Planner API - Database Schema (PostgreSQL)
-- ============================================================================

-- Створення таблиці travel_plans
CREATE TABLE IF NOT EXISTS travel_plans (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    budget DECIMAL(10, 2),
    version INTEGER NOT NULL DEFAULT 1,  -- Для Optimistic Locking
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Створення таблиці locations
CREATE TABLE IF NOT EXISTS locations (
    id SERIAL PRIMARY KEY,
    travel_plan_id INTEGER NOT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    budget DECIMAL(10, 2),
    notes TEXT,
    "order" INTEGER NOT NULL,  -- Порядок локації в плані
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    
    -- Foreign key з каскадним видаленням
    FOREIGN KEY (travel_plan_id) REFERENCES travel_plans(id) ON DELETE CASCADE,
    
    -- Унікальність порядку в межах одного плану
    UNIQUE(travel_plan_id, "order")
);

-- ============================================================================
-- Індекси для покращення продуктивності
-- ============================================================================
CREATE INDEX IF NOT EXISTS idx_locations_travel_plan_id ON locations(travel_plan_id);
CREATE INDEX IF NOT EXISTS idx_locations_order ON locations(travel_plan_id, "order");

-- ============================================================================
-- Тригер для автоматичного оновлення updated_at
-- ============================================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Застосування тригера до таблиць
DROP TRIGGER IF EXISTS update_travel_plans_updated_at ON travel_plans;
CREATE TRIGGER update_travel_plans_updated_at 
    BEFORE UPDATE ON travel_plans
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_locations_updated_at ON locations;
CREATE TRIGGER update_locations_updated_at 
    BEFORE UPDATE ON locations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

