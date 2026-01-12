"""
FastAPI Application з підтримкою шардування
"""

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.routers import travel_plans_sharding, locations_sharding
from app.sharding import init_sharding_manager, get_sharding_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager для ініціалізації шардування"""
    # Startup
    mapping_file = os.getenv('MAPPING_FILE', '/app/config/mapping.json')
    db_user = os.getenv('DB_USER', 'travel')
    db_password = os.getenv('DB_PASSWORD', 'travel_secret')
    
    print(f"Initializing sharding manager with mapping: {mapping_file}")
    manager = init_sharding_manager(mapping_file, db_user, db_password)
    print(f"Connected to {len(manager.get_all_shard_keys())} shards")
    
    yield
    
    # Shutdown
    print("Closing all shard connections...")
    manager.close_all()


app = FastAPI(
    title="Travel Planner API (Sharding)",
    description="API для планування подорожей з підтримкою шардування на 16 БД",
    version="2.0.0",
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Роутери
app.include_router(travel_plans_sharding.router)
app.include_router(locations_sharding.router)


@app.get("/health")
def health_check():
    """Health check endpoint"""
    try:
        manager = get_sharding_manager()
        return {
            "status": "healthy",
            "sharding": "enabled",
            "total_shards": len(manager.get_all_shard_keys()),
            "mapping_version": manager._mapping_version
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e)
        }


@app.get("/")
def root():
    """Root endpoint"""
    return {
        "message": "Travel Planner API with Sharding",
        "version": "2.0.0",
        "docs": "/docs"
    }


if __name__ == "__main__":
    import uvicorn
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", 4567))
    uvicorn.run(app, host=host, port=port)
