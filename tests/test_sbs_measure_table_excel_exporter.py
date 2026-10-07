from datetime import (
    date,
    datetime,
)
from decimal import Decimal
from pathlib import Path

from openpyxl import (
    load_workbook,
)

from automatizador_csv.sources.sbs.measure_table_excel_exporter import (
    SBSMeasureTableExcelExporter,
)
from automatizador_csv.sources.sbs.measure_table_flattener import (
    SBSMeasureTableFlattener,
)
from automatizador_csv.sources.sbs.models import (
    SBSDiscoveryResult,
    SBSMeasure,
    SBSMeasureObservation,
    SBSMeasureTableReport,
    SBSPeriodResource,
)
from automatizador_csv.sources.sbs.pipeline import (
    SBSPipelineResult,
)


SOURCE_URL = (
    "https://www.sbs.gob.pe/"
    "app/stats_net/stats/"
    "EstadisticaSistemaFinancieroResultados.aspx"
    "?c=B-2311"
)


def make_resource(
    year=2026,
    month=1,
):
    return SBSPeriodResource(
        report_code="B-2311",
        year=year,
        month=month,
        month_name="Enero",
        url=(
            "https://intranet2.sbs.gob.pe/"
            "estadistica/financiera/"
            f"{year}/Enero/"
            f"B-2311-{year}-{month:02d}.XLS"
        ),
        filename=(
            f"B-2311-{year}-"
            f"{month:02d}.XLS"
        ),
    )


def make_report(
    year=2026,
    month=1,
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

    credit_type = (
        "CRÉDITOS CORPORATIVOS, "
        "GRANDES, MEDIANAS, "
        "PEQUEÑAS Y A MICROEMPRESAS"
    )

    observations = [
        SBSMeasureObservation(
            category=credit_type,
            category_level="credit_type",
            source_indent=0,
            credit_type=credit_type,
            sector=None,
            subsector=None,
            measure="Número de Deudores 1/",
            value=Decimal("1000"),
            unit=None,
            is_total=False,
        ),
        SBSMeasureObservation(
            category=credit_type,
            category_level="credit_type",
            source_indent=0,
            credit_type=credit_type,
            sector=None,
            subsector=None,
            measure="Total Créditos Directos",
            value=Decimal("150.5"),
            unit="(En miles de soles)",
            is_total=False,
        ),
        SBSMeasureObservation(
            category="Industria manufacturera",
            category_level="sector",
            source_indent=6,
            credit_type=credit_type,
            sector="Industria manufacturera",
            subsector=None,
            measure="Número de Deudores 1/",
            value=Decimal("500"),
            unit=None,
            is_total=False,
        ),
        SBSMeasureObservation(
            category="Industria manufacturera",
            category_level="sector",
            source_indent=6,
            credit_type=credit_type,
            sector="Industria manufacturera",
            subsector=None,
            measure="Total Créditos Directos",
            value=Decimal("60.25"),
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
            measure="Número de Deudores 1/",
            value=Decimal("1500"),
            unit=None,
            is_total=True,
        ),
        SBSMeasureObservation(
            category="TOTAL DE CRÉDITOS",
            category_level="total",
            source_indent=0,
            credit_type=None,
            sector=None,
            subsector=None,
            measure="Total Créditos Directos",
            value=Decimal("290.75"),
            unit="(En miles de soles)",
            is_total=True,
        ),
    ]

    return SBSMeasureTableReport(
        source="SBS",
        report_code="B-2311",
        title=(
            "Créditos Directos y "
            "Número de Deudores de "
            "la Banca Múltiple"
        ),
        report_date=date(
            year,
            month,
            31,
        ),
        report_unit=(
            "(En miles de soles)"
        ),
        sheet_name="4",
        measures=measures,
        observations=observations,
        notes=[
            "Fuente: Anexo N° 3.",
        ],
        source_path=(
            f"B-2311-{year}-"
            f"{month:02d}.XLS"
        ),
    )


def make_result(
    *,
    missing_periods=None,
):
    resource = make_resource()
    report = make_report()

    discovery = SBSDiscoveryResult(
        source="SBS",
        report_code="B-2311",
        source_url=SOURCE_URL,
        resources=[
            resource
        ],
        navigation_path=(
            "Información por Tipo de Institución Financiera",
            "Banca Múltiple",
            "Créditos Directos por Sector Económico",
            "B-2311",
        ),
    )

    flattened = (
        SBSMeasureTableFlattener
        .flatten(
            reports=[
                report
            ],
            resources=[
                resource
            ],
            source_url=SOURCE_URL,
        )
    )

    return SBSPipelineResult(
        discovery=discovery,
        resources=[
            resource
        ],
        reports=[
            report
        ],
        flattened=flattened,
        start_period="2026-01",
        end_period=(
            "2026-02"
            if missing_periods
            else "2026-01"
        ),
        missing_periods=(
            missing_periods
            or []
        ),
    )


def export_result(
    tmp_path: Path,
    *,
    missing_periods=None,
):
    result = make_result(
        missing_periods=(
            missing_periods
        )
    )

    output = (
        tmp_path
        / "b2311.xlsx"
    )

    exported = (
        SBSMeasureTableExcelExporter
        .export(
            result,
            output,
        )
    )

    assert exported == output
    assert output.exists()

    workbook = load_workbook(
        output
    )

    return (
        result,
        workbook,
    )


def normalize_excel_date(
    value,
):
    if isinstance(
        value,
        datetime,
    ):
        return value.date()

    return value


def find_value(
    worksheet,
    key,
):
    for row in range(
        1,
        worksheet.max_row + 1,
    ):
        if (
            worksheet.cell(
                row=row,
                column=1,
            ).value
            == key
        ):
            return (
                worksheet.cell(
                    row=row,
                    column=2,
                ).value
            )

    raise AssertionError(
        f"No encontrado: {key}"
    )


def find_validation(
    worksheet,
    key,
):
    for row in range(
        1,
        worksheet.max_row + 1,
    ):
        if (
            worksheet.cell(
                row=row,
                column=1,
            ).value
            == key
        ):
            return [
                worksheet.cell(
                    row=row,
                    column=column,
                ).value
                for column
                in range(
                    1,
                    5,
                )
            ]

    raise AssertionError(
        f"No encontrado: {key}"
    )


def test_export_creates_expected_sheets(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    assert workbook.sheetnames == [
        "ORIGINAL_SBS",
        "APLANADO",
        "METADATOS",
        "VALIDACION",
    ]


def test_flattened_sheet_preserves_measure_dimensions(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    ws = workbook[
        "APLANADO"
    ]

    headers = [
        ws.cell(
            row=2,
            column=column,
        ).value
        for column
        in range(
            1,
            ws.max_column + 1,
        )
    ]

    assert headers == [
        "Categoría",
        "Nivel jerárquico",
        "Tipo de crédito",
        "Sector",
        "Subsector",
        "Medida",
        "Valor",
        "Unidad",
        "Fecha",
        "año",
        "mes",
        "Es total",
        "Indentación origen",
        "Código reporte",
        "Periodo original",
        "Archivo recurso",
        "URL recurso",
    ]

    assert ws["A3"].value.startswith(
        "CRÉDITOS CORPORATIVOS"
    )

    assert (
        ws["B3"].value
        == "credit_type"
    )

    assert (
        ws["F3"].value
        == "Número de Deudores 1/"
    )

    assert (
        normalize_excel_date(
            ws["I3"].value
        )
        == date(
            2026,
            1,
            31,
        )
    )


def test_flattened_sheet_preserves_measure_specific_units(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    ws = workbook[
        "APLANADO"
    ]

    assert ws["H3"].value is None

    assert (
        ws["H4"].value
        == "(En miles de soles)"
    )


def test_original_sheet_reconstructs_hierarchy_and_measures(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    ws = workbook[
        "ORIGINAL_SBS"
    ]

    assert (
        ws["A5"].value
        == "Categoría"
    )

    assert (
        ws["B5"].value
        == "Número de Deudores 1/"
    )

    assert (
        ws["C5"].value
        == "Total Créditos Directos"
    )

    assert (
        ws["A6"].value
        .startswith(
            "CRÉDITOS CORPORATIVOS"
        )
    )

    assert (
        ws["A7"].value
        == (
            "      "
            "Industria manufacturera"
        )
    )

    assert (
        ws["B7"].value
        == 500
    )

    assert (
        ws["C7"].value
        == 60.25
    )

    assert (
        ws["A8"].value
        == "TOTAL DE CRÉDITOS"
    )


def test_metadata_preserves_family_and_counts(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    ws = workbook[
        "METADATOS"
    ]

    assert (
        find_value(
            ws,
            "Fuente",
        )
== (
    "Superintendencia de Banca, "
    "Seguros y AFP (SBS)"
)
    )

    assert (
        find_value(
            ws,
            "Código reporte",
        )
        == "B-2311"
    )

    assert (
        find_value(
            ws,
            "Ruta de origen",
        )
        == (
            "Información por Tipo de Institución Financiera"
            " >> Banca Múltiple"
            " >> Créditos Directos por Sector Económico"
            " >> B-2311"
        )
    )

    assert (
        find_value(
            ws,
            "Familia estructural",
        )
        == "measure_table"
    )

    assert (
        find_value(
            ws,
            "Observaciones parser",
        )
        == 6
    )

    assert (
        find_value(
            ws,
            "Filas aplanadas",
        )
        == 6
    )


def test_validation_checks_structural_observations(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    ws = workbook[
        "VALIDACION"
    ]

    row = find_validation(
        ws,
        "Observaciones estructurales",
    )

    assert row == [
        "Observaciones estructurales",
        6,
        6,
        "OK",
    ]


def test_validation_reports_global_ok(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    ws = workbook[
        "VALIDACION"
    ]

    global_row = find_validation(
        ws,
        "ESTADO GLOBAL",
    )

    assert (
        global_row[1]
        == "OK"
    )


def test_missing_period_is_warning_not_global_error(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path,
            missing_periods=[
                "2026-02"
            ],
        )
    )

    ws = workbook[
        "VALIDACION"
    ]

    missing = find_validation(
        ws,
        "Periodos no publicados",
    )

    assert missing[2] == 1
    assert (
        missing[3]
        == "ADVERTENCIA"
    )

    global_row = find_validation(
        ws,
        "ESTADO GLOBAL",
    )

    assert (
        global_row[1]
        == "OK"
    )