from fastapi import FastAPI
from fastapi.middleware.cors import (
    CORSMiddleware,
)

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