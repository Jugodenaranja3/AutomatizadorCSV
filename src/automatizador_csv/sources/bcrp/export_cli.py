import argparse
import asyncio
import sys
from pathlib import Path

from .exceptions import BCRPError
from .excel_exporter import BCRPExcelExporter
from .pipeline import BCRPMonthlyPipeline


async def run(
    url: str,
    output: str,
    start_period: str | None,
    end_period: str | None,
) -> int:
    pipeline = BCRPMonthlyPipeline()

    try:
        result = await pipeline.process(
            url=url,
            start_period=start_period,
            end_period=end_period,
        )

        output_path = (
            BCRPExcelExporter.export(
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

    print("PROCESO COMPLETADO")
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
        f"-> {result.end_period}"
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
            "un dataset mensual BCRP."
        )
    )

    parser.add_argument(
        "url",
        help="URL general del dataset BCRPData",
    )

    parser.add_argument(
        "--output",
        default="output/resultado_bcrp.xlsx",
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
            "Opcional. Periodo inicial API. "
            "Ejemplo: 2024-1"
        ),
    )

    parser.add_argument(
        "--to-period",
        dest="end_period",
        default=None,
        help=(
            "Opcional. Periodo final API. "
            "Ejemplo: 2024-3"
        ),
    )

    args = parser.parse_args()

    exit_code = asyncio.run(
        run(
            url=args.url,
            output=args.output,
            start_period=args.start_period,
            end_period=args.end_period,
        )
    )

    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
