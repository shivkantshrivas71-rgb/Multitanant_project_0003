from contextlib import asynccontextmanager
from pathlib import Path
import sys

_BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.config import settings
from app.database import close_database, connect_database
from app.utils.response import error_response, success_response


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_database()
    print("MongoDB connected successfully.")

    yield

    await close_database()
    print("MongoDB connection closed.")


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    message = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(message=message, detail=exc.detail),
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
):
    errors = exc.errors()
    first_msg = (
        errors[0].get("msg", "Validation error.")
        if errors
        else "Validation error."
    )
    cleaned_errors = [
        {
            "loc": err.get("loc"),
            "msg": err.get("msg"),
            "type": err.get("type"),
        }
        for err in errors
    ]
    return JSONResponse(
        status_code=422,
        content=error_response(message=first_msg, detail=cleaned_errors),
    )


_frontend_origin = settings.FRONTEND_URL.rstrip("/")
_cors_origins = [_frontend_origin]
if "localhost" in _frontend_origin:
    _cors_origins.append(_frontend_origin.replace("localhost", "127.0.0.1"))
elif "127.0.0.1" in _frontend_origin:
    _cors_origins.append(_frontend_origin.replace("127.0.0.1", "localhost"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(
    api_router,
    prefix="/api/v1",
)


@app.get("/")
async def root():
    return success_response("Admin Project API is running.")


@app.get("/health")
async def health():
    return success_response("Service is healthy.", {"status": "healthy"})
