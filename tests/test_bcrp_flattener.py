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


def build_daily_result():
    return BCRPApiResult(
        requested_codes=[
            "PD04637PD",
        ],
        batch_count=1,
        series_count=1,
        period_count=2,
        series=[
            BCRPApiSeries(
                code="PD04637PD",
                name=(
                    "TC Interbancario "
                    "(S/ por US$) - Compra"
                ),
                decimals=4,
            ),
        ],
        periods=[
            BCRPApiPeriod(
                period="01.Set.26",
                values={
                    "PD04637PD":
                        "3.36357142857143",
                },
            ),
            BCRPApiPeriod(
                period="02.Set.26",
                values={
                    "PD04637PD":
                        "3.35628571428571",
                },
            ),
        ],
    )


def build_quarterly_result():
    return BCRPApiResult(
        requested_codes=[
            "PN02499AQ",
        ],
        batch_count=1,
        series_count=1,
        period_count=2,
        series=[
            BCRPApiSeries(
                code="PN02499AQ",
                name="Agropecuario",
                decimals=4,
            ),
        ],
        periods=[
            BCRPApiPeriod(
                period="T1.24",
                values={
                    "PN02499AQ":
                        "-0.0305964284497716",
                },
            ),
            BCRPApiPeriod(
                period="T2.24",
                values={
                    "PN02499AQ":
                        "9.52381805636441",
                },
            ),
        ],
    )


def test_flattens_bond_dataset():
    result = (
        BCRPFlattener
        .flatten_monthly(
            build_bonds_result()
        )
    )

    assert result.title == (
        "Tasas de interés de bonos del gobierno peruano"
    )

    assert (
        result.frequency
        == "mensual"
    )

    assert (
        result.row_count
        == 4
    )


def test_creates_category_from_variable_header():
    result = (
        BCRPFlattener
        .flatten_monthly(
            build_bonds_result()
        )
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
    result = (
        BCRPFlattener
        .flatten_monthly(
            build_bonds_result()
        )
    )

    first = result.rows[0]

    assert (
        first.date
        == date(2026, 9, 30)
    )

    assert (
        first.year
        == 2026
    )

    assert (
        first.month
        == 9
    )


def test_preserves_exact_numeric_value():
    result = (
        BCRPFlattener
        .flatten_monthly(
            build_bonds_result()
        )
    )

    assert (
        result.rows[0].value
        == Decimal(
            "6.361857143"
        )
    )

    assert (
        result.rows[1].value
        == Decimal(
            "5.021904762"
        )
    )


def test_preserves_traceability():
    result = (
        BCRPFlattener
        .flatten_monthly(
            build_bonds_result()
        )
    )

    first = result.rows[0]

    assert (
        first.series_code
        == "PD31895MM"
    )

    assert (
        first.original_period
        == "Sep.2026"
    )

    assert (
        first.raw_value
        == "6.361857143"
    )


def test_flattens_daily_period_with_real_date():
    result = (
        BCRPFlattener
        .flatten(
            build_daily_result(),
            frequency="diaria",
            dataset_title=(
                "Tipo de cambio"
            ),
        )
    )

    assert (
        result.frequency
        == "diaria"
    )

    assert (
        result.row_count
        == 2
    )

    first = result.rows[0]

    assert (
        first.date
        == date(2026, 9, 1)
    )

    assert (
        first.year
        == 2026
    )

    assert (
        first.month
        == 9
    )

    assert (
        first.original_period
        == "01.Set.26"
    )

    assert (
        first.value
        == Decimal(
            "3.36357142857143"
        )
    )


def test_flattens_quarterly_period_to_quarter_end():
    result = (
        BCRPFlattener
        .flatten(
            build_quarterly_result(),
            frequency="trimestral",
            dataset_title=(
                "Producto bruto interno "
                "(variación porcentual interanual)"
            ),
        )
    )

    assert (
        result.frequency
        == "trimestral"
    )

    assert (
        result.row_count
        == 2
    )

    assert (
        result.rows[0].date
        == date(2024, 3, 31)
    )

    assert (
        result.rows[1].date
        == date(2024, 6, 30)
    )

    assert (
        result.rows[0].category
        == "Agropecuario"
    )

    assert (
        result.rows[1].value
        == Decimal(
            "9.52381805636441"
        )
    )