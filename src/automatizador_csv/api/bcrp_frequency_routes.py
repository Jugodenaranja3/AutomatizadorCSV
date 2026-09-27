from fastapi import (
    APIRouter,
    HTTPException,
)

from automatizador_csv.sources.bcrp.exceptions import (
    BCRPError,
)
from automatizador_csv.sources.bcrp.frequency_discovery import (
    BCRPFrequencyDiscovery,
)

from .schemas import (
    BCRPAnalyzeRequest,
)


router = APIRouter(
    prefix="/api/bcrp",
    tags=["BCRP"],
)


@router.post("/frequencies")
async def discover_bcrp_frequencies(
    request: BCRPAnalyzeRequest,
):
    """
    Descubre las frecuencias realmente
    disponibles para una página BCRP.

    Ejemplos posibles:

    mensual
    anual

    o:

    mensual
    trimestral
    anual

    No genera URLs artificialmente.
    Usa únicamente enlaces reales
    presentes en BCRPData.
    """

    discovery = (
        BCRPFrequencyDiscovery()
    )

    try:
        result = await discovery.discover(
            request.url
        )

    except BCRPError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    return result.model_dump()