from datetime import date

import pytest

from automatizador_csv.sources.bcrp.exceptions import (
    BCRPParseError,
)
from automatizador_csv.sources.bcrp.time_normalizer import (
    BCRPTimeNormalizer,
)


def test_normalizes_regular_month():
    result = (
        BCRPTimeNormalizer
        .normalize_monthly(
            "Mar.2024"
        )
    )

    assert (
        result.date
        == date(2024, 3, 31)
    )

    assert (
        result.year
        == 2024
    )

    assert (
        result.month
        == 3
    )


def test_normalizes_february_leap_year():
    result = (
        BCRPTimeNormalizer
        .normalize_monthly(
            "Feb.2024"
        )
    )

    assert (
        result.date
        == date(2024, 2, 29)
    )


def test_supports_page_period_format():
    result = (
        BCRPTimeNormalizer
        .normalize_monthly(
            "Ene-1991"
        )
    )

    assert (
        result.date
        == date(1991, 1, 31)
    )


def test_converts_to_bcrp_api_period():
    assert (
        BCRPTimeNormalizer
        .to_api_period(
            "Ago-2026"
        )
        == "2026-8"
    )


def test_rejects_unknown_period():
    with pytest.raises(
        BCRPParseError
    ):
        (
            BCRPTimeNormalizer
            .normalize_monthly(
                "Periodo raro"
            )
        )


def test_normalizes_daily_page_period():
    result = (
        BCRPTimeNormalizer
        .normalize_daily(
            "02-01-1997"
        )
    )

    assert (
        result.date
        == date(1997, 1, 2)
    )

    assert (
        result.year
        == 1997
    )

    assert (
        result.month
        == 1
    )


def test_normalizes_daily_api_period():
    result = (
        BCRPTimeNormalizer
        .normalize_daily(
            "2026-9-4"
        )
    )

    assert (
        result.date
        == date(2026, 9, 4)
    )


def test_normalizes_daily_response_period():
    result = (
        BCRPTimeNormalizer
        .normalize_daily(
            "01.Set.26"
        )
    )

    assert (
        result.date
        == date(2026, 9, 1)
    )


def test_converts_daily_page_period_to_api():
    assert (
        BCRPTimeNormalizer
        .to_api_period(
            "01-09-2026",
            frequency="diaria",
        )
        == "2026-9-1"
    )


def test_rejects_invalid_daily_date():
    with pytest.raises(
        BCRPParseError
    ):
        (
            BCRPTimeNormalizer
            .normalize_daily(
                "31-02-2026"
            )
        )


def test_normalizes_quarterly_page_period():
    result = (
        BCRPTimeNormalizer
        .normalize_quarterly(
            "T1-1981"
        )
    )

    assert (
        result.date
        == date(1981, 3, 31)
    )

    assert (
        result.year
        == 1981
    )

    assert (
        result.month
        == 3
    )


def test_normalizes_quarterly_response_period():
    result = (
        BCRPTimeNormalizer
        .normalize_quarterly(
            "T2.24"
        )
    )

    assert (
        result.date
        == date(2024, 6, 30)
    )


def test_normalizes_quarterly_api_period():
    result = (
        BCRPTimeNormalizer
        .normalize_quarterly(
            "2024-3"
        )
    )

    assert (
        result.date
        == date(2024, 9, 30)
    )


def test_converts_quarterly_page_period_to_api():
    assert (
        BCRPTimeNormalizer
        .to_api_period(
            "T4-2024",
            frequency="trimestral",
        )
        == "2024-4"
    )


def test_rejects_invalid_quarter():
    with pytest.raises(
        BCRPParseError
    ):
        (
            BCRPTimeNormalizer
            .normalize_quarterly(
                "T5-2024"
            )
        )