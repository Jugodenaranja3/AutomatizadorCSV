from fastapi import FastAPI
from fastapi.middleware.cors import (
    CORSMiddleware,
)

from .bcrp_routes import router as bcrp_router


app = FastAPI(
    title="AutomatizadorCSV API",
    version="0.2.0",
    description=(
        "API para descarga, normalización y "
        "aplanado de datasets estadísticos."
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
        "service": "AutomatizadorCSV API",
    }


app.include_router(
    bcrp_router
)
