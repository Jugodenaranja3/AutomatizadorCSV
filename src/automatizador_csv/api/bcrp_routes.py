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

from automatizador_csv.sources.bcrp.analyzer import (
    BCRPAnalyzer,
)
from automatizador_csv.sources.bcrp.exceptions import (
    BCRPApiResponseError,
    BCRPError,
    BCRPRequestError,
)
from automatizador_csv.sources.bcrp.excel_exporter import (
    BCRPExcelExporter,
)
from automatizador_csv.sources.bcrp.pipeline import (
    BCRPPipeline,
)
from automatizador_csv.sources.bcrp.time_normalizer import (
    BCRPTimeNormalizer,
)

from .schemas import (
    BCRPAnalyzeRequest,
    BCRPProcessRequest,
)


router = APIRouter(
    prefix="/api/bcrp",
    tags=["BCRP"],
)


OUTPUT_DIRECTORY = Path(
    "output/web"
)

# MVP:
# registro temporal en memoria
# de archivos generados.
GENERATED_FILES: dict[
    str,
    Path,
] = {}


@router.post("/analyze")
async def analyze_bcrp(
    request: BCRPAnalyzeRequest,
):
    """
    Analiza un dataset específico BCRP.

    Actualmente soporta:

    - mensual;
    - anual.

    Devuelve:

    - metadata;
    - series;
    - rango disponible;
    - periodos API normalizados.
    """

    analyzer = BCRPAnalyzer()

    try:
        dataset = (
            await analyzer.analyze(
                request.url
            )
        )

        (
            start_period,
            end_period,
        ) = (
            BCRPPipeline
            .resolve_full_range(
                dataset
            )
        )

        series_payload = []

        for series in dataset.series:
            api_start_period = (
                BCRPTimeNormalizer
                .to_api_period(
                    series.start_period,
                    frequency=(
                        dataset.frequency
                    ),
                )
            )

            api_end_period = (
                BCRPTimeNormalizer
                .to_api_period(
                    series.end_period,
                    frequency=(
                        dataset.frequency
                    ),
                )
            )

            series_payload.append(
                {
                    "code": (
                        series.code
                    ),
                    "name": (
                        series.name
                    ),
                    "start_period": (
                        series.start_period
                    ),
                    "end_period": (
                        series.end_period
                    ),
                    "api_start_period": (
                        api_start_period
                    ),
                    "api_end_period": (
                        api_end_period
                    ),
                    "last_update": (
                        series.last_update
                    ),
                }
            )

    except (
        BCRPRequestError,
        BCRPApiResponseError,
    ) as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    except BCRPError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    return {
        "source": dataset.source,
        "dataset_name": (
            dataset.dataset_name
        ),
        "frequency": (
            dataset.frequency
        ),
        "series_count": (
            dataset.series_count
        ),
        "source_url": (
            dataset.source_url
        ),
        "available_range": {
            "start": start_period,
            "end": end_period,
        },
        "series": series_payload,
    }


@router.post("/process")
async def process_bcrp(
    request: BCRPProcessRequest,
):
    """
    Ejecuta el pipeline BCRP completo.

    Actualmente soporta:

    - mensual;
    - anual.

    Flujo:

    dataset
      ↓
    selección de series
      ↓
    rango
      ↓
    API BCRP
      ↓
    batching
      ↓
    consolidación
      ↓
    aplanado
      ↓
    validación
      ↓
    Excel
    """

    pipeline = BCRPPipeline()

    try:
        result = (
            await pipeline.process(
                url=request.url,
                start_period=(
                    request.start_period
                ),
                end_period=(
                    request.end_period
                ),
                series_codes=(
                    request.series_codes
                ),
            )
        )

    except (
        BCRPRequestError,
        BCRPApiResponseError,
    ) as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from exc

    except BCRPError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    OUTPUT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_id = uuid4().hex

    output_path = (
        OUTPUT_DIRECTORY
        / f"bcrp_{file_id}.xlsx"
    )

    try:
        BCRPExcelExporter.export(
            result=result,
            output_path=output_path,
        )

    except OSError as exc:
        raise HTTPException(
            status_code=500,
            detail=(
                "No fue posible generar "
                "el archivo Excel."
            ),
        ) from exc

    GENERATED_FILES[
        file_id
    ] = output_path

    missing_values = sum(
        1
        for row
        in result.flattened.rows
        if row.value is None
    )

    expected_rows = (
        result.api_result
        .series_count
        * result.api_result
        .period_count
    )

    validation_status = (
        "OK"
        if (
            expected_rows
            == result.flattened.row_count
        )
        else "ERROR"
    )

    return {
        "status": "completed",
        "source": (
            result.dataset.source
        ),
        "dataset_name": (
            result.dataset.dataset_name
        ),
        "frequency": (
            result.dataset.frequency
        ),
        "series_count": (
            result.api_result
            .series_count
        ),
        "selected_series_codes": (
            result.api_result
            .requested_codes
        ),
        "batch_count": (
            result.api_result
            .batch_count
        ),
        "period_count": (
            result.api_result
            .period_count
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
        "validation": {
            "expected_rows": (
                expected_rows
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
                "/api/bcrp/files/"
                f"{file_id}"
            ),
        },
    }


@router.get("/files/{file_id}")
async def download_bcrp_file(
    file_id: str,
):
    """
    Descarga un Excel generado durante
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
                "Archivo no encontrado."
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
                "El archivo ya no "
                "está disponible."
            ),
        )

    return FileResponse(
        path=path,
        filename=(
            "resultado_bcrp.xlsx"
        ),
        media_type=(
            "application/"
            "vnd.openxmlformats-"
            "officedocument."
            "spreadsheetml.sheet"
        ),
    )