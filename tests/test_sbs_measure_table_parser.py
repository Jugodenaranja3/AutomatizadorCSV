from pathlib import Path

import pytest

from automatizador_csv.sources.sbs.exceptions import (
    SBSParseError,
)
from automatizador_csv.sources.sbs.measure_table_parser import (
    SBSMeasureTableParser,
)


class FakeSheet:
    def __init__(
        self,
        rows,
        name="4",
    ):
        self.rows = rows
        self.name = name

        self.nrows = len(
            rows
        )

        self.ncols = max(
            len(row)
            for row
            in rows
        )

    def cell_value(
        self,
        row_index,
        column_index,
    ):
        row = self.rows[
            row_index
        ]

        if (
            column_index
            >= len(row)
        ):
            return ""

        return row[
            column_index
        ]


class FakeWorkbook:
    def __init__(
        self,
        sheet,
    ):
        self._sheet = sheet

        self.datemode = 0
        self.nsheets = 1

    def sheet_by_index(
        self,
        index,
    ):
        assert index == 0

        return self._sheet


def make_rows(
    *,
    missing_value=None,
    orphan_subsector=False,
):
    blank = [
        "",
        "",
        "",
        "",
        "",
        "",
    ]

    rows = [
        blank,
        [
            (
                "Créditos Directos y "
                "Número de Deudores de "
                "la Banca Múltiple"
            )
        ],
        [
            (
                "por Tipo de Crédito "
                "y Sector Económico"
            )
        ],
        [46234.0],
        [
            "(En miles de soles)"
        ],
        blank,
        [
            "",
            "Número de Deudores 1/",
            (
                "Créditos en "
                "Moneda Nacional"
            ),
            (
                "Créditos en Moneda "
                "Extranjera"
            ),
            (
                "Total Créditos Directos"
            ),
            (
                "Distribución Créditos "
                "Directos %"
            ),
        ],
        blank,
        [
            (
                "CRÉDITOS CORPORATIVOS, "
                "GRANDES, MEDIANAS, "
                "PEQUEÑAS Y A "
                "MICROEMPRESAS"
            ),
            1000.0,
            100.0,
            50.0,
            150.0,
            60.0,
        ],
        [
            (
                "      Agricultura, "
                "ganadería, silvicultura "
                "y pesca"
            ),
            500.0,
            40.0,
            20.0,
            60.0,
            24.0,
        ],
        [
            (
                "          Agricultura, "
                "ganadería y silvicultura"
            ),
            400.0,
            30.0,
            (
                missing_value
                if missing_value
                is not None
                else 10.0
            ),
            40.0,
            16.0,
        ],
        [
            (
                "           Pesca "
                "y acuicultura"
            ),
            100.0,
            10.0,
            10.0,
            20.0,
            8.0,
        ],
        [
            (
                "CRÉDITOS HIPOTECARIOS "
                "PARA VIVIENDA"
            ),
            200.0,
            50.0,
            10.0,
            60.0,
            20.0,
        ],
        [
            "CRÉDITOS DE CONSUMO",
            300.0,
            60.0,
            20.0,
            80.0,
            20.0,
        ],
        [
            "TOTAL DE CRÉDITOS",
            1500.0,
            210.0,
            80.0,
            290.0,
            100.0,
        ],
        blank,
        [
            (
                "Fuente: Anexo N° 3 "
                "Flujo Crediticio por "
                "Tipo de Crédito."
            )
        ],
        [
            (
                "Incluye información "
                "de las sucursales "
                "en el exterior."
            )
        ],
        [
            (
                "1/ Corresponde a la "
                "suma de deudores de "
                "cada empresa."
            )
        ],
    ]

    if orphan_subsector:
        rows[8] = blank
        rows[9] = blank

        rows[10] = [
            "          Subsector sin padre",
            400.0,
            30.0,
            10.0,
            40.0,
            16.0,
        ]

    return rows


def parse_fake_report(
    *,
    missing_value=None,
    orphan_subsector=False,
):
    sheet = FakeSheet(
        make_rows(
            missing_value=(
                missing_value
            ),
            orphan_subsector=(
                orphan_subsector
            ),
        )
    )

    workbook = FakeWorkbook(
        sheet
    )

    return (
        SBSMeasureTableParser
        ._parse_sheet(
            workbook=workbook,
            sheet=sheet,
            source_path=Path(
                "B-2311-jl2026.xls"
            ),
        )
    )


def find_observation(
    report,
    *,
    category,
    measure,
):
    for observation in (
        report.observations
    ):
        if (
            observation.category
            == category
            and
            observation.measure
            == measure
        ):
            return observation

    raise AssertionError(
        "No se encontró la observación."
    )


def test_parses_measure_table_metadata():
    result = (
        parse_fake_report()
    )

    assert (
        result.source
        == "SBS"
    )

    assert (
        result.report_code
        == "B-2311"
    )

    assert (
        result.sheet_name
        == "4"
    )

    assert (
        result.report_date
        .isoformat()
        == "2026-07-31"
    )

    assert (
        result.report_unit
        == "(En miles de soles)"
    )

    assert result.title == (
        "Créditos Directos y "
        "Número de Deudores de "
        "la Banca Múltiple "
        "por Tipo de Crédito "
        "y Sector Económico"
    )


def test_extracts_five_real_measures_and_units():
    result = (
        parse_fake_report()
    )

    assert (
        result.measure_count
        == 5
    )

    assert [
        measure.name
        for measure
        in result.measures
    ] == [
        "Número de Deudores 1/",
        (
            "Créditos en "
            "Moneda Nacional"
        ),
        (
            "Créditos en "
            "Moneda Extranjera"
        ),
        "Total Créditos Directos",
        (
            "Distribución Créditos "
            "Directos %"
        ),
    ]

    assert [
        measure.unit
        for measure
        in result.measures
    ] == [
        None,
        "(En miles de soles)",
        "(En miles de soles)",
        "(En miles de soles)",
        "%",
    ]


def test_preserves_long_format_granularity():
    result = (
        parse_fake_report()
    )

    # 7 filas estadísticas ×
    # 5 medidas.
    assert (
        result.statistical_row_count
        == 7
    )

    assert (
        result.observation_count
        == 35
    )


def test_preserves_credit_sector_subsector_hierarchy():
    result = (
        parse_fake_report()
    )

    sector = find_observation(
        result,
        category=(
            "Agricultura, ganadería, "
            "silvicultura y pesca"
        ),
        measure=(
            "Total Créditos Directos"
        ),
    )

    assert (
        sector.category_level
        == "sector"
    )

    assert (
        sector.credit_type
        == (
            "CRÉDITOS CORPORATIVOS, "
            "GRANDES, MEDIANAS, "
            "PEQUEÑAS Y A "
            "MICROEMPRESAS"
        )
    )

    assert (
        sector.sector
        == (
            "Agricultura, ganadería, "
            "silvicultura y pesca"
        )
    )

    assert (
        sector.subsector
        is None
    )

    subsector = find_observation(
        result,
        category=(
            "Agricultura, ganadería "
            "y silvicultura"
        ),
        measure=(
            "Total Créditos Directos"
        ),
    )

    assert (
        subsector.category_level
        == "subsector"
    )

    assert (
        subsector.sector
        == (
            "Agricultura, ganadería, "
            "silvicultura y pesca"
        )
    )

    assert (
        subsector.subsector
        == (
            "Agricultura, ganadería "
            "y silvicultura"
        )
    )

    assert (
        subsector.source_indent
        >= 9
    )


def test_preserves_top_level_credit_types_and_total():
    result = (
        parse_fake_report()
    )

    mortgage = find_observation(
        result,
        category=(
            "CRÉDITOS HIPOTECARIOS "
            "PARA VIVIENDA"
        ),
        measure=(
            "Total Créditos Directos"
        ),
    )

    assert (
        mortgage.category_level
        == "credit_type"
    )

    assert (
        mortgage.credit_type
        == (
            "CRÉDITOS HIPOTECARIOS "
            "PARA VIVIENDA"
        )
    )

    assert (
        mortgage.sector
        is None
    )

    total = find_observation(
        result,
        category=(
            "TOTAL DE CRÉDITOS"
        ),
        measure=(
            "Total Créditos Directos"
        ),
    )

    assert (
        total.category_level
        == "total"
    )

    assert (
        total.is_total
        is True
    )

    assert (
        total.credit_type
        is None
    )


def test_preserves_missing_measure_value_as_none():
    result = (
        parse_fake_report(
            missing_value=""
        )
    )

    observation = (
        find_observation(
            result,
            category=(
                "Agricultura, ganadería "
                "y silvicultura"
            ),
            measure=(
                "Créditos en "
                "Moneda Extranjera"
            ),
        )
    )

    assert (
        observation.value
        is None
    )

    assert (
        result.missing_values
        == 1
    )


def test_extracts_trailing_source_notes():
    result = (
        parse_fake_report()
    )

    assert (
        len(result.notes)
        == 3
    )

    assert (
        result.notes[0]
        .startswith(
            "Fuente:"
        )
    )

    assert (
        result.notes[1]
        .startswith(
            "Incluye"
        )
    )

    assert (
        result.notes[2]
        .startswith(
            "1/"
        )
    )


def test_rejects_subsector_without_parent_hierarchy():
    with pytest.raises(
        SBSParseError,
        match=(
            "subsector SBS "
            "sin sector padre"
        ),
    ):
        parse_fake_report(
            orphan_subsector=True
        )