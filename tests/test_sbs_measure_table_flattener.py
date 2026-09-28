from datetime import date
from decimal import Decimal

import pytest

from automatizador_csv.sources.sbs.exceptions import (
    SBSParseError,
)
from automatizador_csv.sources.sbs.measure_table_flattener import (
    SBSMeasureTableFlattener,
)
from automatizador_csv.sources.sbs.models import (
    SBSMeasure,
    SBSMeasureObservation,
    SBSMeasureTableReport,
    SBSPeriodResource,
)


SOURCE_URL = (
    "https://www.sbs.gob.pe/"
    "app/stats_net/stats/"
    "EstadisticaSistemaFinancieroResultados.aspx"
    "?c=B-2311"
)


def make_resource(
    year: int,
    month: int,
):
    return SBSPeriodResource(
        report_code="B-2311",
        year=year,
        month=month,
        month_name="Mes",
        url=(
            "https://intranet2.sbs.gob.pe/"
            "estadistica/financiera/"
            f"{year}/Mes/"
            f"B-2311-{year}-{month:02d}.XLS"
        ),
        filename=(
            f"B-2311-{year}-"
            f"{month:02d}.XLS"
        ),
    )


def make_report(
    year: int,
    month: int,
    *,
    first_value=Decimal(
        "233767551.09897003"
    ),
    report_code="B-2311",
):
    measures = [
        SBSMeasure(
            column_index=1,
            name="Número de Deudores 1/",
            unit=None,
        ),
        SBSMeasure(
            column_index=4,
            name="Total Créditos Directos",
            unit="(En miles de soles)",
        ),
    ]

    observations = [
        SBSMeasureObservation(
            category=(
                "CRÉDITOS CORPORATIVOS, "
                "GRANDES, MEDIANAS, "
                "PEQUEÑAS Y A MICROEMPRESAS"
            ),
            category_level="credit_type",
            source_indent=0,
            credit_type=(
                "CRÉDITOS CORPORATIVOS, "
                "GRANDES, MEDIANAS, "
                "PEQUEÑAS Y A MICROEMPRESAS"
            ),
            sector=None,
            subsector=None,
            measure=(
                "Total Créditos Directos"
            ),
            value=first_value,
            unit="(En miles de soles)",
            is_total=False,
        ),
        SBSMeasureObservation(
            category=(
                "Industria manufacturera"
            ),
            category_level="sector",
            source_indent=6,
            credit_type=(
                "CRÉDITOS CORPORATIVOS, "
                "GRANDES, MEDIANAS, "
                "PEQUEÑAS Y A MICROEMPRESAS"
            ),
            sector=(
                "Industria manufacturera"
            ),
            subsector=None,
            measure=(
                "Total Créditos Directos"
            ),
            value=Decimal(
                "48761876.32118"
            ),
            unit="(En miles de soles)",
            is_total=False,
        ),
        SBSMeasureObservation(
            category="Textiles y cueros",
            category_level="subsector",
            source_indent=10,
            credit_type=(
                "CRÉDITOS CORPORATIVOS, "
                "GRANDES, MEDIANAS, "
                "PEQUEÑAS Y A MICROEMPRESAS"
            ),
            sector=(
                "Industria manufacturera"
            ),
            subsector=(
                "Textiles y cueros"
            ),
            measure=(
                "Total Créditos Directos"
            ),
            value=Decimal(
                "4642821.145"
            ),
            unit="(En miles de soles)",
            is_total=False,
        ),
        SBSMeasureObservation(
            category="TOTAL DE CRÉDITOS",
            category_level="total",
            source_indent=0,
            credit_type=None,
            sector=None,
            subsector=None,
            measure=(
                "Total Créditos Directos"
            ),
            value=Decimal(
                "395941293.57169"
            ),
            unit="(En miles de soles)",
            is_total=True,
        ),
    ]

    return SBSMeasureTableReport(
        source="SBS",
        report_code=report_code,
        title=(
            "Créditos Directos y "
            "Número de Deudores de "
            "la Banca Múltiple por "
            "Tipo de Crédito y "
            "Sector Económico"
        ),
        report_date=date(
            year,
            month,
            28,
        ),
        report_unit=(
            "(En miles de soles)"
        ),
        sheet_name="4",
        measures=measures,
        observations=observations,
        notes=[],
        source_path=(
            f"B-2311-{year}-"
            f"{month:02d}.XLS"
        ),
    )


def test_flattens_measure_reports_to_long_format():
    result = (
        SBSMeasureTableFlattener
        .flatten(
            reports=[
                make_report(
                    2026,
                    1,
                )
            ],
            resources=[
                make_resource(
                    2026,
                    1,
                )
            ],
            source_url=SOURCE_URL,
        )
    )

    assert result.source == "SBS"

    assert (
        result.frequency
        == "mensual"
    )

    assert (
        result.report_code
        == "B-2311"
    )

    assert result.report_count == 1
    assert result.resource_count == 1
    assert result.row_count == 4


def test_preserves_native_hierarchy():
    result = (
        SBSMeasureTableFlattener
        .flatten(
            reports=[
                make_report(
                    2026,
                    1,
                )
            ],
            resources=[
                make_resource(
                    2026,
                    1,
                )
            ],
            source_url=SOURCE_URL,
        )
    )

    sector = result.rows[1]

    assert (
        sector.category
        == "Industria manufacturera"
    )

    assert (
        sector.category_level
        == "sector"
    )

    assert (
        sector.source_indent
        == 6
    )

    assert (
        sector.credit_type
        is not None
    )

    assert (
        sector.sector
        == "Industria manufacturera"
    )

    assert sector.subsector is None

    subsector = result.rows[2]

    assert (
        subsector.category_level
        == "subsector"
    )

    assert (
        subsector.sector
        == "Industria manufacturera"
    )

    assert (
        subsector.subsector
        == "Textiles y cueros"
    )


def test_preserves_measure_value_and_unit():
    result = (
        SBSMeasureTableFlattener
        .flatten(
            reports=[
                make_report(
                    2026,
                    1,
                )
            ],
            resources=[
                make_resource(
                    2026,
                    1,
                )
            ],
            source_url=SOURCE_URL,
        )
    )

    first = result.rows[0]

    assert (
        first.measure
        == "Total Créditos Directos"
    )

    assert (
        first.value
        == Decimal(
            "233767551.09897003"
        )
    )

    assert (
        first.unit
        == "(En miles de soles)"
    )


def test_preserves_total_flag():
    result = (
        SBSMeasureTableFlattener
        .flatten(
            reports=[
                make_report(
                    2026,
                    1,
                )
            ],
            resources=[
                make_resource(
                    2026,
                    1,
                )
            ],
            source_url=SOURCE_URL,
        )
    )

    total = result.rows[-1]

    assert total.is_total is True

    assert (
        total.category_level
        == "total"
    )

    assert (
        total.category
        == "TOTAL DE CRÉDITOS"
    )


def test_preserves_date_period_and_resource_traceability():
    resource = make_resource(
        2026,
        2,
    )

    result = (
        SBSMeasureTableFlattener
        .flatten(
            reports=[
                make_report(
                    2026,
                    2,
                )
            ],
            resources=[
                resource
            ],
            source_url=SOURCE_URL,
        )
    )

    first = result.rows[0]

    assert (
        first.date
        == date(
            2026,
            2,
            28,
        )
    )

    assert first.year == 2026
    assert first.month == 2

    assert (
        first.original_period
        == "2026-02"
    )

    assert (
        first.report_code
        == "B-2311"
    )

    assert (
        first.sheet_name
        == "4"
    )

    assert (
        first.resource_filename
        == resource.filename
    )

    assert (
        first.resource_url
        == resource.url
    )

    assert (
        first.source_url
        == SOURCE_URL
    )


def test_preserves_missing_values_as_none():
    result = (
        SBSMeasureTableFlattener
        .flatten(
            reports=[
                make_report(
                    2026,
                    1,
                    first_value=None,
                )
            ],
            resources=[
                make_resource(
                    2026,
                    1,
                )
            ],
            source_url=SOURCE_URL,
        )
    )

    assert (
        result.rows[0].value
        is None
    )

    assert (
        result.missing_values
        == 1
    )


def test_orders_multiple_months_chronologically():
    result = (
        SBSMeasureTableFlattener
        .flatten(
            reports=[
                make_report(
                    2026,
                    3,
                ),
                make_report(
                    2026,
                    1,
                ),
            ],
            resources=[
                make_resource(
                    2026,
                    3,
                ),
                make_resource(
                    2026,
                    1,
                ),
            ],
            source_url=SOURCE_URL,
        )
    )

    periods = [
        row.original_period
        for row
        in result.rows
    ]

    assert periods == (
        ["2026-01"] * 4
        + ["2026-03"] * 4
    )


def test_rejects_report_without_matching_resource():
    with pytest.raises(
        SBSParseError,
        match=(
            "no corresponden "
            "a los mismos periodos"
        ),
    ):
        (
            SBSMeasureTableFlattener
            .flatten(
                reports=[
                    make_report(
                        2026,
                        1,
                    )
                ],
                resources=[
                    make_resource(
                        2026,
                        2,
                    )
                ],
                source_url=SOURCE_URL,
            )
        )