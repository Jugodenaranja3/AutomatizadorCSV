import pytest

from automatizador_csv.sources.bcrp.exceptions import (
    BCRPError,
)
from automatizador_csv.sources.bcrp.pipeline import (
    BCRPMonthlyPipeline,
)


def test_requested_range_inside_available_range():
    BCRPMonthlyPipeline._validate_requested_range(
        start_period="2024-1",
        end_period="2024-3",
        available_start="2005-5",
        available_end="2026-8",
    )


def test_requested_start_before_available_range():
    with pytest.raises(
        BCRPError,
        match="comienza en 2005-5",
    ):
        BCRPMonthlyPipeline._validate_requested_range(
            start_period="2002-3",
            end_period="2026-7",
            available_start="2005-5",
            available_end="2026-8",
        )


def test_requested_end_after_available_range():
    with pytest.raises(
        BCRPError,
        match="termina en 2026-8",
    ):
        BCRPMonthlyPipeline._validate_requested_range(
            start_period="2024-1",
            end_period="2027-1",
            available_start="2005-5",
            available_end="2026-8",
        )


def test_requested_start_after_end():
    with pytest.raises(
        BCRPError,
        match="periodo inicial",
    ):
        BCRPMonthlyPipeline._validate_requested_range(
            start_period="2025-6",
            end_period="2024-6",
            available_start="2005-5",
            available_end="2026-8",
        )