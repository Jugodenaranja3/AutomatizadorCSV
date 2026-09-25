from datetime import date

import pytest

from automatizador_csv.sources.bcrp.exceptions import (
    BCRPParseError,
)
from automatizador_csv.sources.bcrp.time_normalizer import (
    BCRPTimeNormalizer,
)


def test_normalizes_regular_month():
    result = BCRPTimeNormalizer.normalize_monthly(
        "Mar.2024"
    )

    assert result.date == date(2024, 3, 31)
    assert result.year == 2024
    assert result.month == 3


def test_normalizes_february_leap_year():
    result = BCRPTimeNormalizer.normalize_monthly(
        "Feb.2024"
    )

    assert result.date == date(2024, 2, 29)


def test_supports_page_period_format():
    result = BCRPTimeNormalizer.normalize_monthly(
        "Ene-1991"
    )

    assert result.date == date(1991, 1, 31)


def test_converts_to_bcrp_api_period():
    assert (
        BCRPTimeNormalizer.to_api_period(
            "Ago-2026"
        )
        == "2026-8"
    )


def test_rejects_unknown_period():
    with pytest.raises(BCRPParseError):
        BCRPTimeNormalizer.normalize_monthly(
            "Periodo raro"
        )
