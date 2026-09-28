from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter,
    HTTPException,
)
from fastapi.responses import (
    FileResponse,
)

from automatizador_csv.sources.sbs.discovery import (
    SBSResourceDiscovery,
)
from automatizador_csv.sources.sbs.exceptions import (
    SBSError,
)
from automatizador_csv.sources.sbs.family_registry import (
    SBSFamilyRegistry,
)
from automatizador_csv.sources.sbs.pipeline import (
    SBSPipeline,
)

from .sbs_schemas import (
    SBSProcessRequest,
)


router = APIRouter(
    prefix="/api/sbs",
    tags=["SBS"],
)


OUTPUT_DIRECTORY = Path(
    "output/web"
)


GENERATED_FILES: dict[
    str,
    Path,
] = {}


SUPPORTED_REPORTS = {
    "C-1216": {
        "code": "C-1216",
        "name": (
            "Créditos Directos "
            "por Sector Económico "
            "y Caja Municipal"
        ),
        "frequency": "mensual",
        "source_url": (
            "https://www.sbs.gob.pe/"
            "app/stats_net/stats/"
            "EstadisticaSistemaFinanciero"
            "Resultados.aspx"
            "?c=C-1216"
        ),
    },
    "B-2311": {
        "code": "B-2311",
        "name": (
            "Créditos Directos y Número "
            "de Deudores de la Banca "
            "Múltiple por Tipo de Crédito "
            "y Sector Económico"
        ),
        "frequency": "mensual",
        "source_url": (
            "https://www.sbs.gob.pe/"
            "app/stats_net/stats/"
            "EstadisticaSistemaFinanciero"
            "Resultados.aspx"
            "?c=B-2311"
        ),
    },
}


def _normalize_report_code(
    report_code: str,
) -> str:
    return (
        str(report_code)
        .strip()
        .upper()
    )


def _get_report_config(
    report_code: str,
):
    code = (
        _normalize_report_code(
            report_code
        )
    )

    config = (
        SUPPORTED_REPORTS.get(
            code
        )
    )

    if config is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "El reporte SBS no está "
                "habilitado actualmente: "
                f"{code}."
            ),
        )

    return config


@router.get("/reports")
async def list_sbs_reports():
    """
    Devuelve solamente los reportes SBS
    que ya fueron auditados y validados.

    No expone reportes del maestro que
    todavía no tengan soporte comprobado.
    """

    reports = []

    for code in SUPPORTED_REPORTS:
        config = (
            SUPPORTED_REPORTS[
                code
            ]
        )

        handler = (
            SBSFamilyRegistry.resolve(
                code
            )
        )

        reports.append(
            {
                "code": code,
                "name": (
                    config["name"]
                ),
                "frequency": (
                    config[
                        "frequency"
                    ]
                ),
                "family": (
                    handler.family
                ),
                "source_url": (
                    config[
                        "source_url"
                    ]
                ),
            }
        )

    return {
        "source": "SBS",
        "report_count": len(
            reports
        ),
        "reports": reports,
    }


@router.get(
    "/reports/{report_code}/periods"
)
async def get_sbs_periods(
    report_code: str,
):
    """
    Descubre los periodos realmente
    publicados por SBS.

    No construye meses ni URLs
    hipotéticas.
    """

    config = (
        _get_report_config(
            report_code
        )
    )

    discovery_client = (
        SBSResourceDiscovery()
    )

    try:
        discovery = (
            await discovery_client
            .discover(
                config[
                    "source_url"
                ]
            )
        )

    except SBSError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    periods = [
        {
            "period": (
                resource.period
            ),
            "year": (
                resource.year
            ),
            "month": (
                resource.month
            ),
            "month_name": (
                resource.month_name
            ),
            "filename": (
                resource.filename
            ),
        }
        for resource
        in discovery.resources
    ]

    return {
        "source": "SBS",
        "report_code": (
            discovery.report_code
        ),
        "source_url": (
            discovery.source_url
        ),
        "available_range": {
            "start": (
                discovery.start_period
            ),
            "end": (
                discovery.end_period
            ),
        },
        "period_count": len(
            periods
        ),
        "periods": periods,
    }


@router.post("/process")
async def process_sbs(
    request: SBSProcessRequest,
):
    """
    Ejecuta el flujo SBS completo:

    reporte soportado
      ↓
    discovery oficial
      ↓
    selección del rango
      ↓
    descarga XLS
      ↓
    family registry
      ↓
    parser
      ↓
    flattener
      ↓
    exporter
      ↓
    Excel
    """

    config = (
        _get_report_config(
            request.report_code
        )
    )

    try:
        handler = (
            SBSFamilyRegistry.resolve(
                request.report_code
            )
        )

        pipeline = (
            SBSPipeline()
        )

        result = (
            await pipeline.process(
                config[
                    "source_url"
                ],
                start_period=(
                    request.start_period
                ),
                end_period=(
                    request.end_period
                ),
            )
        )

    except SBSError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    OUTPUT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_id = uuid4().hex

    safe_code = (
        request.report_code
        .lower()
        .replace(
            "-",
            "_",
        )
    )

    output_path = (
        OUTPUT_DIRECTORY
        / (
            f"sbs_{safe_code}_"
            f"{file_id}.xlsx"
        )
    )

    try:
        handler.exporter.export(
            result=result,
            output_path=output_path,
        )

    except (
        OSError,
        ValueError,
    ) as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "No fue posible generar "
                "el archivo Excel SBS."
            ),
        ) from exc

    GENERATED_FILES[
        file_id
    ] = output_path

    missing_values = (
        result.flattened
        .missing_values
    )

    validation_status = (
        "OK"
        if (
            result.observation_count
            == result.flattened.row_count
        )
        else "ERROR"
    )

    return {
        "status": "completed",
        "source": "SBS",
        "report_code": (
            request.report_code
        ),
        "report_name": (
            config["name"]
        ),
        "family": (
            handler.family
        ),
        "frequency": "mensual",
        "resource_count": (
            result.resource_count
        ),
        "report_count": (
            result.report_count
        ),
        "observation_count": (
            result.observation_count
        ),
        "flattened_rows": (
            result.flattened
            .row_count
        ),
        "range": {
            "start": (
                result.start_period
            ),
            "end": (
                result.end_period
            ),
        },
        "missing_periods": (
            result.missing_periods
        ),
        "validation": {
            "expected_rows": (
                result.observation_count
            ),
            "obtained_rows": (
                result.flattened
                .row_count
            ),
            "missing_values": (
                missing_values
            ),
            "status": (
                validation_status
            ),
        },
        "file": {
            "id": file_id,
            "download_url": (
                "/api/sbs/files/"
                f"{file_id}"
            ),
        },
    }


@router.get("/files/{file_id}")
async def download_sbs_file(
    file_id: str,
):
    """
    Descarga un Excel SBS generado durante
    la ejecución actual del servidor.
    """

    path = (
        GENERATED_FILES.get(
            file_id
        )
    )

    if path is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "Archivo SBS no encontrado."
            ),
        )

    if not path.exists():
        GENERATED_FILES.pop(
            file_id,
            None,
        )

        raise HTTPException(
            status_code=404,
            detail=(
                "El archivo SBS ya no "
                "está disponible."
            ),
        )

    return FileResponse(
        path=path,
        filename=(
            "resultado_sbs.xlsx"
        ),
        media_type=(
            "application/"
            "vnd.openxmlformats-"
            "officedocument."
            "spreadsheetml.sheet"
        ),
    )