import argparse
import asyncio
import sys

from .exceptions import BCRPError
from .excel_exporter import (
    BCRPExcelExporter,
)
from .pipeline import (
    BCRPPipeline,
)


async def run(
    url: str,
    output: str,
    start_period: str | None,
    end_period: str | None,
    series_codes: (
        list[str] | None
    ),
) -> int:
    pipeline = (
        BCRPPipeline()
    )

    try:
        result = (
            await pipeline.process(
                url=url,
                start_period=(
                    start_period
                ),
                end_period=(
                    end_period
                ),
                series_codes=(
                    series_codes
                ),
            )
        )

        output_path = (
            BCRPExcelExporter
            .export(
                result=result,
                output_path=output,
            )
        )

    except BCRPError as exc:
        print(
            f"ERROR: {exc}",
            file=sys.stderr,
        )

        return 1

    print(
        "PROCESO COMPLETADO"
    )

    print(
        f"Dataset: "
        f"{result.dataset.dataset_name}"
    )

    print(
        f"Frecuencia: "
        f"{result.dataset.frequency}"
    )

    print(
        f"Series: "
        f"{result.dataset.series_count}"
    )

    print(
        f"Rango: "
        f"{result.start_period} "
        f"-> "
        f"{result.end_period}"
    )

    print(
        f"Periodos: "
        f"{result.api_result.period_count}"
    )

    print(
        f"Filas aplanadas: "
        f"{result.flattened.row_count}"
    )

    print(
        f"Archivo: "
        f"{output_path.resolve()}"
    )

    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Descarga, aplana y exporta "
            "un dataset BCRP."
        )
    )

    parser.add_argument(
        "url",
        help=(
            "URL específica del "
            "dataset BCRPData."
        ),
    )

    parser.add_argument(
        "--output",
        default=(
            "output/"
            "resultado_bcrp.xlsx"
        ),
        help=(
            "Ruta del Excel resultante. "
            "Por defecto: "
            "output/resultado_bcrp.xlsx"
        ),
    )

    parser.add_argument(
        "--from-period",
        dest="start_period",
        default=None,
        help=(
            "Periodo inicial API. "
            "Mensual: 2024-1. "
            "Anual: 2024."
        ),
    )

    parser.add_argument(
        "--to-period",
        dest="end_period",
        default=None,
        help=(
            "Periodo final API. "
            "Mensual: 2024-3. "
            "Anual: 2025."
        ),
    )

    parser.add_argument(
        "--series",
        nargs="*",
        default=None,
        help=(
            "Opcional. Códigos de las "
            "series que se procesarán. "
            "Si se omite, se procesan "
            "todas."
        ),
    )

    args = (
        parser.parse_args()
    )

    exit_code = asyncio.run(
        run(
            url=args.url,
            output=args.output,
            start_period=(
                args.start_period
            ),
            end_period=(
                args.end_period
            ),
            series_codes=(
                args.series
            ),
        )
    )

    raise SystemExit(
        exit_code
    )


if __name__ == "__main__":
    main()