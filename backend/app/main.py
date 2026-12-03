from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.routes.ask import router as ask_router
from app.routes.debug import router as debug_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Fail fast: a missing GROQ_API_KEY stops startup with a clear error,
    # instead of surfacing later as a 500 on the first question.
    get_settings()
    yield


app = FastAPI(title="MF FAQ Assistant", version="0.1.0", lifespan=lifespan)
app.include_router(ask_router)
app.include_router(debug_router)


@app.get("/api/health")
def health():
    settings = get_settings()
    return {
        "status": "ok",
        "model": settings.groq_model,
        "embedding_model": settings.embedding_model,
    }
