from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.auth import router as auth_router
from app.database import init_db, seed_invite_codes
from app.dependencies import require_auth
from app.rate_limit import limiter
from app.scenarios import list_scenarios, load_templates
from app.sessions import router as sessions_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await seed_invite_codes()
    load_templates()
    yield


app = FastAPI(title="Pharmacy Tutor", lifespan=lifespan)
app.state.limiter = limiter


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={"detail": "Invalid input"},
    )


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "Rate limit exceeded"},
    )


app.include_router(auth_router)
app.include_router(sessions_router)

scenarios_router = APIRouter(prefix="/api", tags=["scenarios"])


@scenarios_router.get("/scenarios")
async def get_scenarios(token: dict = Depends(require_auth)):
    return list_scenarios()


app.include_router(scenarios_router)


@app.get("/api/health")
async def health_check():
    return {"status": "ok"}
