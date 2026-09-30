import base64
import os
import secrets
from pathlib import Path

from fastapi import (
    FastAPI,
    Request,
)
from fastapi.middleware.cors import (
    CORSMiddleware,
)
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .bcrp_dataset_routes import (
    router as bcrp_dataset_router,
)
from .bcrp_frequency_routes import (
    router as bcrp_frequency_router,
)
from .bcrp_routes import (
    router as bcrp_router,
)
from .sbs_routes import (
    router as sbs_router,
)


app = FastAPI(
    title="AutomatizadorCSV API",
    version="0.4.0",
    description=(
        "API para descubrimiento, "
        "descarga, normalización y "
        "aplanado de datasets "
        "estadísticos."
    ),
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


APP_USERNAME = os.getenv(
    "APP_USERNAME"
)

APP_PASSWORD = os.getenv(
    "APP_PASSWORD"
)


def unauthorized_response():
    return JSONResponse(
        status_code=401,
        content={
            "detail": (
                "Authentication required"
            )
        },
        headers={
            "WWW-Authenticate": (
                'Basic realm="AutomatizadorCSV"'
            )
        },
    )


@app.middleware("http")
async def access_control(
    request: Request,
    call_next,
):
    if request.url.path == "/health":
        return await call_next(request)

    auth_disabled = (
        not APP_USERNAME
        and not APP_PASSWORD
    )

    if auth_disabled:
        return await call_next(request)

    auth_misconfigured = (
        not APP_USERNAME
        or not APP_PASSWORD
    )

    if auth_misconfigured:
        return JSONResponse(
            status_code=500,
            content={
                "detail": (
                    "Application authentication "
                    "is misconfigured"
                )
            },
        )

    authorization = request.headers.get(
        "Authorization",
        "",
    )

    if not authorization.startswith(
        "Basic "
    ):
        return unauthorized_response()

    encoded_credentials = (
        authorization.removeprefix(
            "Basic "
        ).strip()
    )

    try:
        decoded_credentials = (
            base64.b64decode(
                encoded_credentials,
                validate=True,
            ).decode("utf-8")
        )

        username, password = (
            decoded_credentials.split(
                ":",
                1,
            )
        )
    except (
        ValueError,
        UnicodeDecodeError,
    ):
        return unauthorized_response()

    username_matches = (
        secrets.compare_digest(
            username,
            APP_USERNAME,
        )
    )

    password_matches = (
        secrets.compare_digest(
            password,
            APP_PASSWORD,
        )
    )

    if not (
        username_matches
        and password_matches
    ):
        return unauthorized_response()

    return await call_next(request)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": (
            "AutomatizadorCSV API"
        ),
        "version": "0.4.0",
    }


app.include_router(
    bcrp_router
)

app.include_router(
    bcrp_frequency_router
)

app.include_router(
    bcrp_dataset_router
)

app.include_router(
    sbs_router
)


frontend_dist = Path(
    "web/dist"
)

if frontend_dist.is_dir():
    app.mount(
        "/",
        StaticFiles(
            directory=frontend_dist,
            html=True,
        ),
        name="frontend",
    )