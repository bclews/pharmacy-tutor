from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Pharmacy Tutor", lifespan=lifespan)


@app.get("/api/health")
async def health_check():
    return {"status": "ok"}
