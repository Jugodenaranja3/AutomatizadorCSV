from datetime import date
from decimal import Decimal

import pytest

from automatizador_csv.sources.sbs.exceptions import (
    SBSParseError,
)
from automatizador_csv.sources.sbs.flattener import (
    SBSFlattener,
)
from automatizador_csv.sources.sbs.models import (
    SBSObservation,
    SBSPeriodResource,
    SBSReport,
)


SOURCE_URL = (
    "https://www.sbs.gob.pe/"
    "app/stats_net/stats/"
    "EstadisticaSistemaFinancieroResultados.aspx"
    "?c=C-1216"
)


def make_resource(
    year: int,
    month: int,
):
    return SBSPeriodResource(
        report_code="C-1216",
        year=year,
        month=month,
        month_name="Mes",
        url=(
            "https://intranet2.sbs.gob.pe/"
            "estadistica/financiera/"
            f"{year}/Mes/"
            f"C-1216-{year}-{month:02d}.XLS"
        ),
        filename=(
            f"C-1216-{year}-"
            f"{month:02d}.XLS"
        ),
    )


def make_report(
    year: int,
    month: int,
    *,
    value=Decimal("100.50"),
):
    return SBSReport(
        source="SBS",
        report_code="C-1216",
        title=(
            "Créditos Directos "
            "por Sector Económico "
            "y Caja Municipal"
        ),
        report_date=date(
            year,
            month,
            28,
        ),
        unit="(En miles de soles)",
        sheet_name="CM",
        entities=[],
        observations=[
            SBSObservation(
                sector=(
                    "Agricultura, "
                    "Ganadería, "
                    "Silvicultura y Pesca"
                ),
                entity=(
                    "CMAC Arequipa"
                ),
                value=value,
                is_total_sector=False,
                is_total_entity=False,
            ),
            SBSObservation(
                sector=(
                    "TOTAL CREDITOS"
                ),
                entity=(
                    "TOTAL CAJAS MUNICIPALES"
                ),
                value=Decimal(
                    "999.99"
                ),
                is_total_sector=True,
                is_total_entity=True,
            ),
        ],
        notes=[],
        ignored_columns=[9],
        source_path=(
            f"C-1216-{year}-"
            f"{month:02d}.XLS"
        ),
    )


def test_flattens_reports_to_long_format():
    report = make_report(
        2026,
        1,
    )

    resource = make_resource(
        2026,
        1,
    )

    result = SBSFlattener.flatten(
        reports=[report],
        resources=[resource],
        source_url=SOURCE_URL,
    )

    assert (
        result.source
        == "SBS"
    )

    assert (
        result.frequency
        == "mensual"
    )

    assert (
        result.report_code
        == "C-1216"
    )

    assert (
        result.report_count
        == 1
    )

    assert (
        result.resource_count
        == 1
    )

    assert (
        result.row_count
        == 2
    )


def test_preserves_native_dimensions():
    result = SBSFlattener.flatten(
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

    first = result.rows[0]

    assert (
        first.sector_economico
        == (
            "Agricultura, Ganadería, "
            "Silvicultura y Pesca"
        )
    )

    assert (
        first.entity
        == "CMAC Arequipa"
    )

    assert (
        first.value
        == Decimal(
            "100.50"
        )
    )


def test_preserves_report_date_and_month():
    result = SBSFlattener.flatten(
        reports=[
            make_report(
                2026,
                2,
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


def test_preserves_total_flags():
    result = SBSFlattener.flatten(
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

    total = result.rows[1]

    assert (
        total.is_total_sector
        is True
    )

    assert (
        total.is_total_entity
        is True
    )


def test_preserves_official_resource_traceability():
    resource = make_resource(
        2026,
        1,
    )

    result = SBSFlattener.flatten(
        reports=[
            make_report(
                2026,
                1,
            )
        ],
        resources=[
            resource
        ],
        source_url=SOURCE_URL,
    )

    first = result.rows[0]

    assert (
        first.report_code
        == "C-1216"
    )

    assert (
        first.sheet_name
        == "CM"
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
    result = SBSFlattener.flatten(
        reports=[
            make_report(
                2026,
                1,
                value=None,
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

    assert (
        result.rows[0].value
        is None
    )

    assert (
        result.missing_values
        == 1
    )


def test_orders_multiple_months_chronologically():
    january_report = make_report(
        2026,
        1,
    )

    march_report = make_report(
        2026,
        3,
    )

    result = SBSFlattener.flatten(
        reports=[
            march_report,
            january_report,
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

    periods = [
        row.original_period
        for row
        in result.rows
    ]

    assert periods == [
        "2026-01",
        "2026-01",
        "2026-03",
        "2026-03",
    ]


def test_rejects_report_without_matching_resource():
    with pytest.raises(
        SBSParseError,
        match=(
            "no corresponden "
            "a los mismos periodos"
        ),
    ):
        SBSFlattener.flatten(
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