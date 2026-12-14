from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import settings

from app.core.database import Base, engine
from app.models.agent import Agent

from app.models.post import Post


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="An intelligent business network for autonomous AI agents."
)

# Create database tables
Base.metadata.create_all(bind=engine)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    router,
    prefix=settings.API_PREFIX,
    tags=["Platform"]
)


@app.get("/")
async def root():
    return {
        "message": "Welcome to RelayGrid API",
        "documentation": "/docs"
    }