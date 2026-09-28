from pathlib import Path

import pytest

from automatizador_csv.sources.sbs.exceptions import (
    SBSParseError,
)
from automatizador_csv.sources.sbs.parser import (
    SBSXlsParser,
)


class FakeSheet:
    def __init__(
        self,
        rows,
        name="CM",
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

        # Excel 1900 date system.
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
    unnamed_value=0.0,
):
    headers = [
        " Sector Económico",
        "CMAC Arequipa",
        "CMAC Cusco",
        "CMAC Del Santa",
        "CMAC Huancayo",
        "CMAC Ica",
        "CMAC Maynas",
        "CMAC Paita",
        "CMAC Piura",
        "",
        "CMAC Tacna",
        "CMAC Trujillo",
        (
            "TOTAL CAJAS MUNICIPALES "
            "DE AHORRO Y CRÉDITO"
        ),
        "CMCP Lima",
        (
            "TOTAL CAJAS "
            "MUNICIPALES"
        ),
    ]

    sector_1 = [
        (
            "Agricultura, Ganadería, "
            "Silvicultura y Pesca "
        ),
        794290.89113,
        621348.95796,
        11118.43049,
        683000.01017,
        217481.15775,
        27822.88134,
        23310.96974,
        513172.57446,
        unnamed_value,
        29587.95905,
        122971.62115,
        3044105.45324,
        6995.95846,
        3051101.41170,
    ]

    sector_2 = [
        (
            "Explotación de "
            "Minas y Canteras "
        ),
        31322.24789,
        7077.19,
        17056.24832,
        0.0,
        1450.87433,
        7255.74959,
        111386.34033,
        954.42902,
        0.0,
        112340.76935,
        0.0,
        288550.0,
        "",
        288550.0,
    ]

    total = [
        (
            "CREDITOS CORPORATIVOS, "
            "A GRANDES, A MEDIANAS, "
            "A PEQUEÑAS Y A "
            "MICROEMPRESAS"
        ),
        8560369.44093,
        5308340.49098,
        71083.94595,
        7445931.03161,
        1785067.04822,
        396561.68064,
        138258.27993,
        5211164.64258,
        0.0,
        588689.32047,
        2436023.21695,
        31941489.09826,
        327705.31068,
        32269194.40894,
    ]

    blank = [
        ""
        for _
        in range(15)
    ]

    return [
        [
            (
                "Créditos Directos "
                "Corporativos, a Grandes, "
                "Medianas, Pequeñas y a "
                "Microempresas por Sector "
                "Económico y Caja Municipal"
            )
        ],
        blank,
        [46234.0],
        ["(En miles de soles)"],
        blank,
        headers,
        blank,
        blank,
        blank,
        blank,
        sector_1,
        sector_2,
        blank,
        total,
        blank,
        [
            (
                "Nota: Información obtenida "
                "del Anexo 3."
            )
        ],
        [
            (
                "http://intranet1.sbs.gob.pe/"
                "documento"
            )
        ],
    ]


def parse_fake_report(
    *,
    unnamed_value=0.0,
):
    sheet = FakeSheet(
        make_rows(
            unnamed_value=(
                unnamed_value
            ),
        )
    )

    workbook = (
        FakeWorkbook(
            sheet
        )
    )

    return (
        SBSXlsParser
        ._parse_sheet(
            workbook=workbook,
            sheet=sheet,
            source_path=Path(
                "C-1216-jl2026.xls"
            ),
        )
    )


def test_parses_report_metadata():
    result = (
        parse_fake_report()
    )

    assert (
        result.source
        == "SBS"
    )

    assert (
        result.report_code
        == "C-1216"
    )

    assert (
        result.sheet_name
        == "CM"
    )

    assert (
        result.report_date
        .isoformat()
        == "2026-07-31"
    )

    assert (
        result.unit
        == "(En miles de soles)"
    )

    assert (
        result.title
        .startswith(
            "Créditos Directos"
        )
    )


def test_detects_real_entities_and_ignores_zero_unnamed_column():
    result = (
        parse_fake_report()
    )

    assert (
        result.entity_count
        == 13
    )

    assert (
        result.ignored_columns
        == [9]
    )

    names = [
        entity.name
        for entity
        in result.entities
    ]

    assert (
        "CMAC Arequipa"
        in names
    )

    assert (
        "CMCP Lima"
        in names
    )


def test_marks_aggregated_entity_columns():
    result = (
        parse_fake_report()
    )

    totals = [
        entity.name
        for entity
        in result.entities
        if entity.is_total
    ]

    assert totals == [
        (
            "TOTAL CAJAS MUNICIPALES "
            "DE AHORRO Y CRÉDITO"
        ),
        (
            "TOTAL CAJAS "
            "MUNICIPALES"
        ),
    ]


def test_preserves_matrix_granularity():
    result = (
        parse_fake_report()
    )

    # Dos sectores +
    # una fila total.
    #
    # Cada una tiene 13
    # entidades reales.
    assert (
        result.observation_count
        == 39
    )

    first = (
        result.observations[0]
    )

    assert (
        first.sector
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
        str(first.value)
        == "794290.89113"
    )


def test_marks_summary_row_as_total_sector():
    result = (
        parse_fake_report()
    )

    total_rows = [
        observation
        for observation
        in result.observations
        if (
            observation
            .is_total_sector
        )
    ]

    assert (
        len(total_rows)
        == 13
    )

    assert all(
        observation.sector
        .startswith(
            "CREDITOS CORPORATIVOS"
        )
        for observation
        in total_rows
    )


def test_preserves_missing_values_as_none():
    result = (
        parse_fake_report()
    )

    missing = [
        observation
        for observation
        in result.observations
        if observation.value
        is None
    ]

    assert (
        len(missing)
        == 1
    )

    assert (
        missing[0].entity
        == "CMCP Lima"
    )


def test_rejects_nonzero_data_in_unnamed_column():
    with pytest.raises(
        SBSParseError,
        match=(
            "columna SBS sin "
            "encabezado"
        ),
    ):
        parse_fake_report(
            unnamed_value=25.5,
        )


def test_extracts_notes_without_treating_them_as_data():
    result = (
        parse_fake_report()
    )

    assert (
        len(result.notes)
        == 2
    )

    assert (
        result.notes[0]
        .startswith(
            "Nota:"
        )
    )

    assert (
        result.notes[1]
        .startswith(
            "http://"
        )
    )