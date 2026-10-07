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

def build_multilevel_result():
    return BCRPApiResult(
        requested_codes=[
            "SERIE_1",
            "SERIE_2",
        ],
        batch_count=1,
        series_count=2,
        period_count=1,
        series=[
            BCRPApiSeries(
                code="SERIE_1",
                name=(
                    "Tasas de interés - Bonos - "
                    "Gobierno - Soles"
                ),
                decimals=2,
            ),
            BCRPApiSeries(
                code="SERIE_2",
                name=(
                    "Tasas de interés - Bonos - "
                    "Gobierno - Dólares"
                ),
                decimals=2,
            ),
        ],
        periods=[
            BCRPApiPeriod(
                period="Ene.2026",
                values={
                    "SERIE_1": "1.1",
                    "SERIE_2": "2.2",
                },
            ),
        ],
    )


def test_supports_category_product_and_subproduct():
    result = BCRPFlattener.flatten(
        build_multilevel_result(),
        frequency="mensual",
        dataset_title="Tasas de interés",
    )

    assert result.title == "Tasas de interés"
    assert result.hierarchy_headers == (
        "Categoria",
        "Producto",
        "Subproducto",
    )
    assert result.promoted_hierarchy == (
        ("Categoria", "Bonos"),
        ("Producto", "Gobierno"),
    )
    assert result.promoted_category == "Bonos"
    assert result.rows[0].hierarchy == (
        "Bonos",
        "Gobierno",
        "Soles",
    )
    assert result.rows[1].hierarchy == (
        "Bonos",
        "Gobierno",
        "Dólares",
    )
    # Compatibilidad: category conserva el
    # primer nivel real aunque luego Excel lo
    # promueva por redundancia.
    assert result.rows[0].category == "Bonos"


def test_keeps_category_when_any_series_varies():
    source = build_multilevel_result()
    source.series[1].name = (
        "Tasas de interés - Monedas - "
        "Gobierno - Dólares"
    )

    result = BCRPFlattener.flatten(
        source,
        frequency="mensual",
        dataset_title="Tasas de interés",
    )

    assert result.promoted_category is None
    assert result.promoted_hierarchy == (
        ("Producto", "Gobierno"),
    )
    assert result.rows[0].hierarchy[0] == "Bonos"
    assert result.rows[1].hierarchy[0] == "Monedas"


def test_redundancy_is_evaluated_by_series_not_period_rows():
    source = build_multilevel_result()
    source.periods = [
        BCRPApiPeriod(
            period=f"{month}.2026",
            values={
                "SERIE_1": "1",
                "SERIE_2": "2",
            },
        )
        for month in (
            "Ene",
            "Feb",
            "Mar",
            "Abr",
        )
    ]
    source.period_count = 4

    result = BCRPFlattener.flatten(
        source,
        frequency="mensual",
        dataset_title="Tasas de interés",
    )

    # Hay 8 filas aplanadas, pero la categoría
    # se decide usando las 2 series.
    assert result.row_count == 8
    assert result.promoted_hierarchy == (
        ("Categoria", "Bonos"),
        ("Producto", "Gobierno"),
    )
    assert result.promoted_category == "Bonos"


def test_keeps_each_level_that_varies():
    source = build_multilevel_result()
    source.series[1].name = (
        "Tasas de interés - Bonos - "
        "Empresas - Dólares"
    )

    result = BCRPFlattener.flatten(
        source,
        frequency="mensual",
        dataset_title="Tasas de interés",
    )

    assert result.promoted_hierarchy == (
        ("Categoria", "Bonos"),
    )
    assert result.rows[0].hierarchy == (
        "Bonos",
        "Gobierno",
        "Soles",
    )
    assert result.rows[1].hierarchy == (
        "Bonos",
        "Empresas",
        "Dólares",
    )


def test_supports_ten_hierarchy_levels():
    levels = [
        "Categoria",
        "Producto",
        "Subproducto",
        "L4",
        "L5",
        "L6",
        "L7",
        "L8",
        "L9",
        "L10",
    ]

    source = BCRPApiResult(
        requested_codes=["SERIE_10"],
        batch_count=1,
        series_count=1,
        period_count=1,
        series=[
            BCRPApiSeries(
                code="SERIE_10",
                name=(
                    "Titulo - "
                    + " - ".join(levels)
                ),
            ),
        ],
        periods=[
            BCRPApiPeriod(
                period="2026",
                values={
                    "SERIE_10": "1",
                },
            ),
        ],
    )

    result = BCRPFlattener.flatten(
        source,
        frequency="anual",
        dataset_title="Titulo",
    )

    assert len(result.rows[0].hierarchy) == 10
    assert result.hierarchy_headers == (
        "Categoria",
        "Producto",
        "Subproducto",
        "Nivel 4",
        "Nivel 5",
        "Nivel 6",
        "Nivel 7",
        "Nivel 8",
        "Nivel 9",
        "Nivel 10",
    )


def test_rejects_more_than_ten_hierarchy_levels():
    import pytest
    from automatizador_csv.sources.bcrp.exceptions import (
        BCRPParseError,
    )

    levels = [f"L{index}" for index in range(1, 12)]

    source = BCRPApiResult(
        requested_codes=["SERIE_11"],
        batch_count=1,
        series_count=1,
        period_count=1,
        series=[
            BCRPApiSeries(
                code="SERIE_11",
                name=(
                    "Titulo - "
                    + " - ".join(levels)
                ),
            ),
        ],
        periods=[
            BCRPApiPeriod(
                period="2026",
                values={
                    "SERIE_11": "1",
                },
            ),
        ],
    )

    with pytest.raises(
        BCRPParseError,
        match="máximo de 10",
    ):
        BCRPFlattener.flatten(
            source,
            frequency="anual",
            dataset_title="Titulo",
        )

def test_dataset_title_with_internal_separator_is_removed_completely():
    source = BCRPApiResult(
        requested_codes=[
            "SERIE_1",
            "SERIE_2",
        ],
        batch_count=1,
        series_count=2,
        period_count=1,
        series=[
            BCRPApiSeries(
                code="SERIE_1",
                name=(
                    "Mercado - tasas - Soles"
                ),
            ),
            BCRPApiSeries(
                code="SERIE_2",
                name=(
                    "Mercado - tasas - Dólares"
                ),
            ),
        ],
        periods=[
            BCRPApiPeriod(
                period="Ene.2026",
                values={
                    "SERIE_1": "1",
                    "SERIE_2": "2",
                },
            ),
        ],
    )

    result = BCRPFlattener.flatten(
        source,
        frequency="mensual",
        dataset_title="Mercado - tasas",
    )

    assert result.title == "Mercado - tasas"
    assert result.hierarchy_headers == (
        "Categoria",
    )
    assert result.promoted_hierarchy == ()
    assert result.rows[0].hierarchy == (
        "Soles",
    )
    assert result.rows[1].hierarchy == (
        "Dólares",
    )
