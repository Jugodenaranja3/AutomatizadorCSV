from datetime import date
from decimal import Decimal

from automatizador_csv.sources.bcrp.flattener import (
    BCRPFlattener,
)
from automatizador_csv.sources.bcrp.models import (
    BCRPApiPeriod,
    BCRPApiResult,
    BCRPApiSeries,
)


def build_bonds_result():
    return BCRPApiResult(
        requested_codes=[
            "PD31895MM",
            "PD31896MM",
        ],
        batch_count=1,
        series_count=2,
        period_count=2,
        series=[
            BCRPApiSeries(
                code="PD31895MM",
                name=(
                    "Tasas de interés de bonos del gobierno "
                    "peruano - Rendimiento del Bono del "
                    "gobierno peruano a 10 años (en S/)"
                ),
                decimals=4,
            ),
            BCRPApiSeries(
                code="PD31896MM",
                name=(
                    "Tasas de interés de bonos del gobierno "
                    "peruano - Rendimiento del Bono del "
                    "gobierno peruano a 10 años (en US$)"
                ),
                decimals=4,
            ),
        ],
        periods=[
            BCRPApiPeriod(
                period="Sep.2026",
                values={
                    "PD31895MM": "6.361857143",
                    "PD31896MM": "5.021904762",
                },
            ),
            BCRPApiPeriod(
                period="Oct.2026",
                values={
                    "PD31895MM": "6.522468182",
                    "PD31896MM": "5.652468182",
                },
            ),
        ],
    )


def test_flattens_bond_dataset():
    result = BCRPFlattener.flatten_monthly(
        build_bonds_result()
    )

    assert result.title == (
        "Tasas de interés de bonos del gobierno peruano"
    )

    assert result.frequency == "mensual"
    assert result.row_count == 4


def test_creates_category_from_variable_header():
    result = BCRPFlattener.flatten_monthly(
        build_bonds_result()
    )

    assert result.rows[0].category == (
        "Rendimiento del Bono del gobierno peruano "
        "a 10 años (en S/)"
    )

    assert result.rows[1].category == (
        "Rendimiento del Bono del gobierno peruano "
        "a 10 años (en US$)"
    )


def test_creates_real_end_of_month_date():
    result = BCRPFlattener.flatten_monthly(
        build_bonds_result()
    )

    first = result.rows[0]

    assert first.date == date(2026, 9, 30)
    assert first.year == 2026
    assert first.month == 9


def test_preserves_exact_numeric_value():
    result = BCRPFlattener.flatten_monthly(
        build_bonds_result()
    )

    assert result.rows[0].value == Decimal(
        "6.361857143"
    )

    assert result.rows[1].value == Decimal(
        "5.021904762"
    )


def test_preserves_traceability():
    result = BCRPFlattener.flatten_monthly(
        build_bonds_result()
    )

    first = result.rows[0]

    assert first.series_code == "PD31895MM"
    assert first.original_period == "Sep.2026"
    assert first.raw_value == "6.361857143"

