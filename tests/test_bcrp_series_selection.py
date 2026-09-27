import pytest

from automatizador_csv.sources.bcrp.exceptions import (
    BCRPError,
)
from automatizador_csv.sources.bcrp.models import (
    BCRPDataset,
    BCRPSeries,
)
from automatizador_csv.sources.bcrp.pipeline import (
    BCRPMonthlyPipeline,
)


def make_dataset() -> BCRPDataset:
    return BCRPDataset(
        source="BCRP",
        frequency="mensual",
        dataset_name="Dataset de prueba",
        series_count=3,
        source_url="https://example.com",
        series=[
            BCRPSeries(
                code="SERIE_A",
                name="Dataset - Serie A",
                start_period="May-2005",
                end_period="Ago-2026",
                last_update="01-09-2026",
                result_url="https://example.com/a",
            ),
            BCRPSeries(
                code="SERIE_B",
                name="Dataset - Serie B",
                start_period="Jul-2009",
                end_period="Ago-2026",
                last_update="01-09-2026",
                result_url="https://example.com/b",
            ),
            BCRPSeries(
                code="SERIE_C",
                name="Dataset - Serie C",
                start_period="Ene-2015",
                end_period="Dic-2025",
                last_update="01-09-2026",
                result_url="https://example.com/c",
            ),
        ],
    )


def test_none_selects_all_series():
    dataset = make_dataset()

    selected = (
        BCRPMonthlyPipeline._select_series(
            dataset,
            None,
        )
    )

    assert [
        item.code
        for item in selected
    ] == [
        "SERIE_A",
        "SERIE_B",
        "SERIE_C",
    ]


def test_selects_only_requested_series():
    dataset = make_dataset()

    selected = (
        BCRPMonthlyPipeline._select_series(
            dataset,
            [
                "SERIE_C",
                "SERIE_A",
            ],
        )
    )

    assert [
        item.code
        for item in selected
    ] == [
        "SERIE_C",
        "SERIE_A",
    ]


def test_empty_selection_is_rejected():
    dataset = make_dataset()

    with pytest.raises(
        BCRPError,
        match="al menos una serie",
    ):
        BCRPMonthlyPipeline._select_series(
            dataset,
            [],
        )


def test_unknown_series_is_rejected():
    dataset = make_dataset()

    with pytest.raises(
        BCRPError,
        match="NO_EXISTE",
    ):
        BCRPMonthlyPipeline._select_series(
            dataset,
            ["NO_EXISTE"],
        )


def test_selected_series_changes_full_range():
    original = make_dataset()

    selected = (
        BCRPMonthlyPipeline._select_series(
            original,
            ["SERIE_B"],
        )
    )

    filtered = original.model_copy(
        update={
            "series": selected,
            "series_count": len(
                selected
            ),
        }
    )

    start, end = (
        BCRPMonthlyPipeline.resolve_full_range(
            filtered
        )
    )

    assert start == "2009-7"
    assert end == "2026-8"