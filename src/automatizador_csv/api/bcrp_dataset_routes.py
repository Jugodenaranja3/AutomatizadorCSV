from fastapi import (
    APIRouter,
    HTTPException,
)

from automatizador_csv.sources.bcrp.dataset_discovery import (
    BCRPDatasetDiscovery,
)
from automatizador_csv.sources.bcrp.exceptions import (
    BCRPError,
)

from .schemas import (
    BCRPAnalyzeRequest,
)


router = APIRouter(
    prefix="/api/bcrp",
    tags=["BCRP"],
)


@router.post("/datasets")
async def discover_bcrp_datasets(
    request: BCRPAnalyzeRequest,
):
    """
    Descubre los datasets/variantes
    disponibles dentro de una categoría
    o página BCRP.

    Ejemplo:

    /mensuales/inflacion

    puede contener:

    - índice Dic.2021
    - variación mensual
    - variación acumulada
    - variación 12 meses
    - etc.
    """

    discovery = (
        BCRPDatasetDiscovery()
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