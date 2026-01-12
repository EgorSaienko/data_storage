from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import travel_plans, locations
from app.config import settings

app = FastAPI(title="TravelerAPI", version="1.0.0")

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, 
                   allow_methods=["*"], allow_headers=["*"])

app.include_router(travel_plans.router)
app.include_router(locations.router)


@app.get("/health")
def health_check():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)
