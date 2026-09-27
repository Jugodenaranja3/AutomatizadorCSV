import pytest

from automatizador_csv.sources.bcrp.exceptions import (
    BCRPError,
)
from automatizador_csv.sources.bcrp.pipeline import (
    BCRPPipeline,
)


def test_requested_range_inside_available_range():
    BCRPPipeline._validate_requested_range(
        start_period="2024-1",
        end_period="2024-3",
        available_start="2005-5",
        available_end="2026-8",
        frequency="mensual",
    )


def test_requested_start_before_available_range():
    with pytest.raises(
        BCRPError,
        match="comienza en 2005-5",
    ):
        (
            BCRPPipeline
            ._validate_requested_range(
                start_period="2002-3",
                end_period="2026-7",
                available_start="2005-5",
                available_end="2026-8",
                frequency="mensual",
            )
        )


def test_requested_end_after_available_range():
    with pytest.raises(
        BCRPError,
        match="termina en 2026-8",
    ):
        (
            BCRPPipeline
            ._validate_requested_range(
                start_period="2024-1",
                end_period="2027-1",
                available_start="2005-5",
                available_end="2026-8",
                frequency="mensual",
            )
        )


def test_requested_start_after_end():
    with pytest.raises(
        BCRPError,
        match="periodo inicial",
    ):
        (
            BCRPPipeline
            ._validate_requested_range(
                start_period="2025-6",
                end_period="2024-6",
                available_start="2005-5",
                available_end="2026-8",
                frequency="mensual",
            )
        )


def test_daily_range_inside_available_range():
    (
        BCRPPipeline
        ._validate_requested_range(
            start_period="2026-9-1",
            end_period="2026-9-4",
            available_start="1997-1-2",
            available_end="2026-9-24",
            frequency="diaria",
        )
    )


def test_daily_range_before_available_is_rejected():
    with pytest.raises(
        BCRPError,
        match="comienza en 1997-1-2",
    ):
        (
            BCRPPipeline
            ._validate_requested_range(
                start_period="1996-12-31",
                end_period="1997-1-3",
                available_start="1997-1-2",
                available_end="2026-9-24",
                frequency="diaria",
            )
        )


def test_quarterly_range_inside_available_range():
    (
        BCRPPipeline
        ._validate_requested_range(
            start_period="2024-1",
            end_period="2024-2",
            available_start="1981-1",
            available_end="2026-2",
            frequency="trimestral",
        )
    )


def test_quarterly_range_after_available_is_rejected():
    with pytest.raises(
        BCRPError,
        match="termina en 2026-2",
    ):
        (
            BCRPPipeline
            ._validate_requested_range(
                start_period="2026-1",
                end_period="2026-3",
                available_start="1981-1",
                available_end="2026-2",
                frequency="trimestral",
            )
        )