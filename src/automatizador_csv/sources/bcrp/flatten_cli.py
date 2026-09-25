import argparse
import asyncio
import json
import sys

from .analyzer import BCRPAnalyzer
from .api_client import BCRPApiClient
from .exceptions import BCRPError
from .flattener import BCRPFlattener


async def run(
    url: str,
    start_period: str,
    end_period: str,
) -> int:
    analyzer = BCRPAnalyzer()
    api = BCRPApiClient()

    try:
        dataset = await analyzer.analyze(url)

        codes = [
            series.code
            for series in dataset.series
        ]

        series_names = {
            series.code: series.name
            for series in dataset.series
        }

        api_result = await api.fetch_many(
            codes=codes,
            series_names=series_names,
            start_period=start_period,
            end_period=end_period,
            language="esp",
        )

        if dataset.frequency != "mensual":
            print(
                "ERROR: Este aplanador inicial solamente "
                "soporta frecuencia mensual.",
                file=sys.stderr,
            )
            return 1

        flattened = BCRPFlattener.flatten_monthly(
            api_result
        )

    except BCRPError as exc:
        print(
            f"ERROR: {exc}",
            file=sys.stderr,
        )
        return 1

    output = {
        "source": dataset.source,
        "dataset_name": dataset.dataset_name,
        "frequency": dataset.frequency,
        "series_count": dataset.series_count,
        "batch_count": api_result.batch_count,
        "period_count": api_result.period_count,
        "flattened_title": flattened.title,
        "flattened_rows": flattened.row_count,
        "rows": [
            {
                "category": row.category,
                "date": row.date.isoformat(),
                "year": row.year,
                "month": row.month,
                "value": (
                    str(row.value)
                    if row.value is not None
                    else None
                ),
                "series_code": row.series_code,
                "original_period": row.original_period,
            }
            for row in flattened.rows
        ],
    }

    print(
        json.dumps(
            output,
            ensure_ascii=False,
            indent=2,
        )
    )

    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Descarga y aplana un dataset mensual BCRP."
        )
    )

    parser.add_argument(
        "url",
        help="URL general del dataset BCRPData",
    )

    parser.add_argument(
        "--from-period",
        required=True,
        dest="start_period",
        help="Periodo inicial API. Ejemplo: 2024-1",
    )

    parser.add_argument(
        "--to-period",
        required=True,
        dest="end_period",
        help="Periodo final API. Ejemplo: 2024-3",
    )

    args = parser.parse_args()

    exit_code = asyncio.run(
        run(
            url=args.url,
            start_period=args.start_period,
            end_period=args.end_period,
        )
    )

    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
