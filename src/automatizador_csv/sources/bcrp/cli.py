import argparse
import asyncio
import json
import sys

from .analyzer import BCRPAnalyzer
from .exceptions import BCRPError


async def run(url: str) -> int:
    analyzer = BCRPAnalyzer()

    try:
        dataset = await analyzer.analyze(url)
    except BCRPError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        json.dumps(
            dataset.model_dump(),
            ensure_ascii=False,
            indent=2,
        )
    )

    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Analiza una página general de series BCRPData."
    )
    parser.add_argument(
        "url",
        help="URL general de BCRPData",
    )

    args = parser.parse_args()

    exit_code = asyncio.run(run(args.url))
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
