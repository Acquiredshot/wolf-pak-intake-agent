"""FastAPI entrypoint for the Wolf-Pak Intake Agent."""

from __future__ import annotations

import warnings
from contextlib import asynccontextmanager

warnings.filterwarnings("ignore", message="The default value of `allowed_objects`")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.api import router
from app.database import init_db, session_factory
from app.seed import ensure_seed
from app.services import IntakeError


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    init_db()
    session = session_factory()()
    try:
        ensure_seed(session)
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Wolf-Pak Intake Agent",
        version=__version__,
        summary="Human-in-the-loop intake for a Michigan home-services company.",
        lifespan=_lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)

    @app.exception_handler(IntakeError)
    def _intake_error(_request, exc: IntakeError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})

    return app


app = create_app()
