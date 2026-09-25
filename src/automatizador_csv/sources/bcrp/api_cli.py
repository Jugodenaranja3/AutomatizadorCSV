import argparse
import asyncio
import json
import sys

from .analyzer import BCRPAnalyzer
from .api_client import BCRPApiClient
from .exceptions import BCRPError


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

        result = await api.fetch_many(
            codes=codes,
            series_names=series_names,
            start_period=start_period,
            end_period=end_period,
            language="esp",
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
        "discovered_series": dataset.series_count,
        "api_series": result.series_count,
        "batch_count": result.batch_count,
        "period_count": result.period_count,
        "requested_codes": result.requested_codes,
        "series": [
            serie.model_dump()
            for serie in result.series
        ],
        "periods": [
            period.model_dump()
            for period in result.periods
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
            "Descubre las series de una página BCRP "
            "y obtiene sus datos mediante la API oficial."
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
        help="Periodo inicial BCRP. Ejemplo: 2024-1",
    )

    parser.add_argument(
        "--to-period",
        required=True,
        dest="end_period",
        help="Periodo final BCRP. Ejemplo: 2024-3",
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
