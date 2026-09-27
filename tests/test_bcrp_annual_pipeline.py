from decimal import Decimal

import pytest

from automatizador_csv.sources.bcrp.exceptions import (
    BCRPError,
    BCRPParseError,
)
from automatizador_csv.sources.bcrp.flattener import (
    BCRPFlattener,
)
from automatizador_csv.sources.bcrp.models import (
    BCRPApiPeriod,
    BCRPApiResult,
    BCRPApiSeries,
    BCRPDataset,
    BCRPSeries,
)
from automatizador_csv.sources.bcrp.pipeline import (
    BCRPPipeline,
)
from automatizador_csv.sources.bcrp.time_normalizer import (
    BCRPTimeNormalizer,
)


def make_annual_dataset() -> BCRPDataset:
    return BCRPDataset(
        source="BCRP",
        frequency="anual",
        dataset_name=(
            "Índices fin de periodo "
            "(variación porcentual)"
        ),
        series_count=2,
        source_url=(
            "https://example.com/anual"
        ),
        series=[
            BCRPSeries(
                code="SERIE_A",
                name="IPC",
                start_period="1926",
                end_period="2025",
                last_update=(
                    "14-05-2026"
                ),
                result_url=(
                    "https://example.com/a"
                ),
            ),
            BCRPSeries(
                code="SERIE_B",
                name="Subyacente",
                start_period="2002",
                end_period="2025",
                last_update=(
                    "14-05-2026"
                ),
                result_url=(
                    "https://example.com/b"
                ),
            ),
        ],
    )


def make_api_result() -> BCRPApiResult:
    return BCRPApiResult(
        source="BCRP",
        requested_codes=[
            "SERIE_A",
            "SERIE_B",
        ],
        batch_count=1,
        series_count=2,
        period_count=2,
        series=[
            BCRPApiSeries(
                code="SERIE_A",
                name=(
                    "Índices fin de periodo "
                    "(variación porcentual) "
                    "- IPC"
                ),
                decimals=1,
            ),
            BCRPApiSeries(
                code="SERIE_B",
                name=(
                    "Índices fin de periodo "
                    "(variación porcentual) "
                    "- Subyacente"
                ),
                decimals=1,
            ),
        ],
        periods=[
            BCRPApiPeriod(
                period="2023",
                values={
                    "SERIE_A": "3.2",
                    "SERIE_B": "2.9",
                },
            ),
            BCRPApiPeriod(
                period="2024",
                values={
                    "SERIE_A": "2.0",
                    "SERIE_B": "n.d.",
                },
            ),
        ],
    )


def test_annual_period_normalizes_to_year_end():
    normalized = (
        BCRPTimeNormalizer
        .normalize_annual(
            "2024"
        )
    )

    assert (
        str(normalized.date)
        == "2024-12-31"
    )

    assert (
        normalized.year
        == 2024
    )

    assert (
        normalized.month
        == 12
    )


def test_invalid_annual_period_is_rejected():
    with pytest.raises(
        BCRPParseError,
        match="YYYY",
    ):
        (
            BCRPTimeNormalizer
            .normalize_annual(
                "Ene-2024"
            )
        )


def test_annual_full_range_uses_selected_series():
    original = (
        make_annual_dataset()
    )

    selected = (
        BCRPPipeline
        ._select_series(
            original,
            ["SERIE_B"],
        )
    )

    filtered = (
        original.model_copy(
            update={
                "series": selected,
                "series_count": 1,
            }
        )
    )

    start, end = (
        BCRPPipeline
        .resolve_full_range(
            filtered
        )
    )

    assert start == "2002"
    assert end == "2025"


def test_annual_range_before_available_is_rejected():
    with pytest.raises(
        BCRPError,
        match="comienza en 2002",
    ):
        (
            BCRPPipeline
            ._validate_requested_range(
                start_period="1990",
                end_period="2025",
                available_start="2002",
                available_end="2025",
                frequency="anual",
            )
        )


def test_annual_flattener_creates_four_rows():
    flattened = (
        BCRPFlattener
        .flatten(
            make_api_result(),
            frequency="anual",
            dataset_title=(
                "Índices fin de periodo "
                "(variación porcentual)"
            ),
        )
    )

    assert (
        flattened.frequency
        == "anual"
    )

    assert (
        flattened.row_count
        == 4
    )

    assert (
        flattened.title
        == (
            "Índices fin de periodo "
            "(variación porcentual)"
        )
    )

    assert (
        flattened.rows[0]
        .category
        == "IPC"
    )

    assert (
        flattened.rows[0]
        .value
        == Decimal("3.2")
    )

    assert (
        str(
            flattened.rows[0]
            .date
        )
        == "2023-12-31"
    )


def test_annual_missing_value_is_none():
    flattened = (
        BCRPFlattener
        .flatten(
            make_api_result(),
            frequency="anual",
            dataset_title=(
                "Índices fin de periodo "
                "(variación porcentual)"
            ),
        )
    )

    missing = [
        row
        for row
        in flattened.rows
        if (
            row.original_period
            == "2024"
            and row.series_code
            == "SERIE_B"
        )
    ]

    assert (
        len(missing)
        == 1
    )

    assert (
        missing[0].value
        is None
    )


def test_annual_unknown_series_is_rejected():
    dataset = (
        make_annual_dataset()
    )

    with pytest.raises(
        BCRPError,
        match="NO_EXISTE",
    ):
        (
            BCRPPipeline
            ._select_series(
                dataset,
                ["NO_EXISTE"],
            )
        )