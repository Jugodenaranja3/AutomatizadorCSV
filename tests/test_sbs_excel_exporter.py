from datetime import (
    date,
    datetime,
)
from decimal import Decimal
from pathlib import Path

from openpyxl import (
    load_workbook,
)

from automatizador_csv.sources.sbs.excel_exporter import (
    SBSExcelExporter,
)
from automatizador_csv.sources.sbs.flattener import (
    SBSFlattener,
)
from automatizador_csv.sources.sbs.models import (
    SBSDiscoveryResult,
    SBSEntity,
    SBSObservation,
    SBSPeriodResource,
    SBSReport,
)
from automatizador_csv.sources.sbs.pipeline import (
    SBSPipelineResult,
)


SOURCE_URL = (
    "https://www.sbs.gob.pe/"
    "app/stats_net/stats/"
    "EstadisticaSistemaFinancieroResultados.aspx"
    "?c=C-1216"
)


def make_resource(
    year: int = 2026,
    month: int = 1,
):
    return SBSPeriodResource(
        report_code="C-1216",
        year=year,
        month=month,
        month_name="Enero",
        url=(
            "https://intranet2.sbs.gob.pe/"
            "estadistica/financiera/"
            f"{year}/Enero/"
            f"C-1216-{year}-{month:02d}.XLS"
        ),
        filename=(
            f"C-1216-{year}-"
            f"{month:02d}.XLS"
        ),
    )


def make_report(
    year: int = 2026,
    month: int = 1,
):
    entities = [
        SBSEntity(
            column_index=1,
            name="CMAC Arequipa",
            is_total=False,
        ),
        SBSEntity(
            column_index=2,
            name=(
                "TOTAL CAJAS MUNICIPALES"
            ),
            is_total=True,
        ),
    ]

    observations = [
        SBSObservation(
            sector="Agricultura",
            entity="CMAC Arequipa",
            value=Decimal("100.50"),
            is_total_sector=False,
            is_total_entity=False,
        ),
        SBSObservation(
            sector="Agricultura",
            entity=(
                "TOTAL CAJAS MUNICIPALES"
            ),
            value=Decimal("150.75"),
            is_total_sector=False,
            is_total_entity=True,
        ),
        SBSObservation(
            sector="TOTAL CREDITOS",
            entity="CMAC Arequipa",
            value=Decimal("900.25"),
            is_total_sector=True,
            is_total_entity=False,
        ),
        SBSObservation(
            sector="TOTAL CREDITOS",
            entity=(
                "TOTAL CAJAS MUNICIPALES"
            ),
            value=Decimal("999.99"),
            is_total_sector=True,
            is_total_entity=True,
        ),
    ]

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
            31,
        ),
        unit="(En miles de soles)",
        sheet_name="CM",
        entities=entities,
        observations=observations,
        notes=[
            "Nota: reporte de prueba.",
            "https://www.sbs.gob.pe/",
        ],
        ignored_columns=[9],
        source_path=(
            f"C-1216-{year}-"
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
        report_code="C-1216",
        source_url=SOURCE_URL,
        resources=[
            resource
        ],
        navigation_path=(
            "Información por Tipo de Institución Financiera",
            "Cajas Municipales",
            (
                "Créditos a Actividades Empresariales "
                "por Sector Económico"
            ),
            "C-1216",
        ),
    )

    flattened = SBSFlattener.flatten(
        reports=[
            report
        ],
        resources=[
            resource
        ],
        source_url=SOURCE_URL,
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
        / "sbs.xlsx"
    )

    exported = (
        SBSExcelExporter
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


def find_metadata_value(
    worksheet,
    key: str,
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
        f"No se encontró "
        f"el metadato: {key}"
    )


def find_validation_row(
    worksheet,
    key: str,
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
        f"No se encontró "
        f"la validación: {key}"
    )


def test_export_creates_expected_sheets(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    assert (
        workbook.sheetnames
        == [
            "ORIGINAL_SBS",
            "APLANADO",
            "METADATOS",
            "VALIDACION",
        ]
    )


def test_flattened_sheet_preserves_native_dimensions(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    worksheet = (
        workbook[
            "APLANADO"
        ]
    )

    headers = [
        worksheet.cell(
            row=2,
            column=column,
        ).value
        for column
        in range(
            1,
            worksheet.max_column + 1,
        )
    ]

    assert headers == [
        "Sector Económico",
        "Entidad",
        "Fecha",
        "año",
        "mes",
        "Valor",
        "Unidad",
        "Es total sector",
        "Es total entidad",
        "Código reporte",
        "Periodo original",
        "Archivo recurso",
        "URL recurso",
    ]

    assert (
        worksheet["A3"].value
        == "Agricultura"
    )

    assert (
        worksheet["B3"].value
        == "CMAC Arequipa"
    )

    assert (
        normalize_excel_date(
            worksheet["C3"].value
        )
        == date(
            2026,
            1,
            31,
        )
    )

    assert (
        worksheet["D3"].value
        == 2026
    )

    assert (
        worksheet["E3"].value
        == 1
    )


def test_flattened_sheet_preserves_numeric_value(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    worksheet = (
        workbook[
            "APLANADO"
        ]
    )

    assert (
        worksheet["F3"].value
        == 100.5
    )


def test_original_sheet_reconstructs_source_matrix(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    worksheet = (
        workbook[
            "ORIGINAL_SBS"
        ]
    )

    assert (
        worksheet["A2"].value
        == "Periodo"
    )

    assert (
        worksheet["B2"].value
        == "2026-01"
    )

    assert (
        worksheet["A5"].value
        == "Sector Económico"
    )

    assert (
        worksheet["B5"].value
        == "CMAC Arequipa"
    )

    assert (
        worksheet["C5"].value
        == (
            "TOTAL CAJAS MUNICIPALES"
        )
    )

    assert (
        worksheet["A6"].value
        == "Agricultura"
    )

    assert (
        worksheet["B6"].value
        == 100.5
    )

    assert (
        worksheet["C6"].value
        == 150.75
    )


def test_metadata_preserves_source_and_temporal_semantics(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    worksheet = (
        workbook[
            "METADATOS"
        ]
    )

    assert (
        find_metadata_value(
            worksheet,
            "Fuente",
        )
        == (
            "Superintendencia de Banca, "
            "Seguros y AFP (SBS)"
        )
    )

    assert (
        find_metadata_value(
            worksheet,
            "Código reporte",
        )
        == "C-1216"
    )

    assert (
        find_metadata_value(
            worksheet,
            "Ruta de origen",
        )
        == (
            "Información por Tipo de Institución Financiera"
            " >> Cajas Municipales"
            " >> Créditos a Actividades Empresariales "
            "por Sector Económico"
            " >> C-1216"
        )
    )

    assert (
        find_metadata_value(
            worksheet,
            "Inicio disponible",
        )
        == "2026-01"
    )

    assert (
        find_metadata_value(
            worksheet,
            "Fin disponible",
        )
        == "2026-01"
    )

    assert (
        find_metadata_value(
            worksheet,
            "Convención temporal",
        )
        == (
            "Fecha de cierre publicada "
            "dentro de cada XLS oficial SBS"
        )
    )


def test_metadata_records_resource_counts(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    worksheet = (
        workbook[
            "METADATOS"
        ]
    )

    assert (
        find_metadata_value(
            worksheet,
            "Cantidad de recursos",
        )
        == 1
    )

    assert (
        find_metadata_value(
            worksheet,
            "Cantidad de reportes",
        )
        == 1
    )

    assert (
        find_metadata_value(
            worksheet,
            "Filas aplanadas",
        )
        == 4
    )


def test_validation_reports_global_ok(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path
        )
    )

    worksheet = (
        workbook[
            "VALIDACION"
        ]
    )

    global_row = (
        find_validation_row(
            worksheet,
            "ESTADO GLOBAL",
        )
    )

    assert (
        global_row[1]
        == "OK"
    )


def test_missing_published_period_is_warning_not_global_error(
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

    worksheet = (
        workbook[
            "VALIDACION"
        ]
    )

    missing_row = (
        find_validation_row(
            worksheet,
            "Periodos no publicados",
        )
    )

    assert (
        missing_row[2]
        == 1
    )

    assert (
        missing_row[3]
        == "ADVERTENCIA"
    )

    global_row = (
        find_validation_row(
            worksheet,
            "ESTADO GLOBAL",
        )
    )

    assert (
        global_row[1]
        == "OK"
    )
