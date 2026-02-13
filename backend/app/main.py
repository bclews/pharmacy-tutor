from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import init_db, seed_invite_codes


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await seed_invite_codes()
    yield


app = FastAPI(title="Pharmacy Tutor", lifespan=lifespan)


@app.get("/api/health")
async def health_check():
    return {"status": "ok"}
