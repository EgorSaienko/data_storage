from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from app.routers import travel_plans, locations
from app.config import settings
import time

app = FastAPI(
    title="TravelerAPI",
    description="REST API для планування подорожей з підтримкою конкурентного доступу",
    version="1.0.0"
)

# CORS middleware для дозволу запитів з різних джерел
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Підключення роутерів
app.include_router(travel_plans.router)
app.include_router(locations.router)


@app.get("/health", status_code=200)
def health_check():
    """Health check endpoint для перевірки доступності сервісу"""
    return {"status": "healthy", "service": "TravelerAPI"}


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Глобальний обробник винятків"""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"}
    )


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Middleware для відстеження часу виконання запитів"""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=True
    )


