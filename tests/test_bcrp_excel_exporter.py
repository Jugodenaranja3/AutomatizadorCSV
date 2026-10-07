from datetime import (
    date,
    datetime,
)
from pathlib import Path

from openpyxl import (
    load_workbook,
)

from automatizador_csv.sources.bcrp.excel_exporter import (
    BCRPExcelExporter,
)
from automatizador_csv.sources.bcrp.flattener import (
    BCRPFlattener,
)
from automatizador_csv.sources.bcrp.models import (
    BCRPApiPeriod,
    BCRPApiResult,
    BCRPApiSeries,
    BCRPDataset,
    BCRPSeries,
)
from automatizador_csv.sources.bcrp.pipeline import (
    BCRPPipelineResult,
)


def make_result(
    *,
    frequency: str,
) -> BCRPPipelineResult:
    configurations = {
        "diaria": {
            "title": (
                "Dataset diario"
            ),
            "category": (
                "Serie diaria"
            ),
            "code": (
                "SERIE_D"
            ),
            "page_start": (
                "01-09-2026"
            ),
            "page_end": (
                "02-09-2026"
            ),
            "api_start": (
                "2026-9-1"
            ),
            "api_end": (
                "2026-9-2"
            ),
            "periods": [
                (
                    "01.Set.26",
                    "10.5",
                ),
                (
                    "02.Set.26",
                    "11.5",
                ),
            ],
        },
        "mensual": {
            "title": (
                "Dataset mensual"
            ),
            "category": (
                "Serie mensual"
            ),
            "code": (
                "SERIE_M"
            ),
            "page_start": (
                "Ene-2000"
            ),
            "page_end": (
                "Dic-2025"
            ),
            "api_start": (
                "2024-1"
            ),
            "api_end": (
                "2024-2"
            ),
            "periods": [
                (
                    "Ene.2024",
                    "20.5",
                ),
                (
                    "Feb.2024",
                    "21.5",
                ),
            ],
        },
        "trimestral": {
            "title": (
                "Dataset trimestral"
            ),
            "category": (
                "Serie trimestral"
            ),
            "code": (
                "SERIE_Q"
            ),
            "page_start": (
                "T1-2024"
            ),
            "page_end": (
                "T2-2024"
            ),
            "api_start": (
                "2024-1"
            ),
            "api_end": (
                "2024-2"
            ),
            "periods": [
                (
                    "T1.24",
                    "30.5",
                ),
                (
                    "T2.24",
                    "31.5",
                ),
            ],
        },
        "anual": {
            "title": (
                "Dataset anual"
            ),
            "category": (
                "Serie anual"
            ),
            "code": (
                "SERIE_A"
            ),
            "page_start": (
                "2023"
            ),
            "page_end": (
                "2024"
            ),
            "api_start": (
                "2023"
            ),
            "api_end": (
                "2024"
            ),
            "periods": [
                (
                    "2023",
                    "40.5",
                ),
                (
                    "2024",
                    "41.5",
                ),
            ],
        },
    }

    config = configurations[
        frequency
    ]

    dataset = BCRPDataset(
        source="BCRP",
        frequency=frequency,
        dataset_name=(
            config["title"]
        ),
        series_count=1,
        source_url=(
            "https://"
            "estadisticas.bcrp.gob.pe/"
            "estadisticas/series/"
            f"{frequency}/prueba"
        ),
        navigation_path=(
            "Consulta de Series",
            "Por Categoría",
            "Grupo de prueba",
            "Categoría de prueba",
            "Mensuales",
            "Dataset mensual - (1 serie)",
        ),
        series=[
            BCRPSeries(
                code=(
                    config["code"]
                ),
                name=(
                    config[
                        "category"
                    ]
                ),
                start_period=(
                    config[
                        "page_start"
                    ]
                ),
                end_period=(
                    config[
                        "page_end"
                    ]
                ),
                last_update=(
                    "27-09-2026"
                ),
                result_url=(
                    "https://"
                    "estadisticas.bcrp.gob.pe/"
                    "resultado/prueba"
                ),
            ),
        ],
    )

    api_result = (
        BCRPApiResult(
            source="BCRP",
            requested_codes=[
                config["code"],
            ],
            batch_count=1,
            series_count=1,
            period_count=2,
            series=[
                BCRPApiSeries(
                    code=(
                        config[
                            "code"
                        ]
                    ),
                    name=(
                        f"{config['title']} "
                        f"- "
                        f"{config['category']}"
                    ),
                    decimals=4,
                ),
            ],
            periods=[
                BCRPApiPeriod(
                    period=period,
                    values={
                        config[
                            "code"
                        ]: value,
                    },
                )
                for (
                    period,
                    value,
                )
                in config[
                    "periods"
                ]
            ],
        )
    )

    flattened = (
        BCRPFlattener
        .flatten(
            api_result,
            frequency=frequency,
            dataset_title=(
                config["title"]
            ),
        )
    )

    return BCRPPipelineResult(
        dataset=dataset,
        api_result=api_result,
        flattened=flattened,
        start_period=(
            config["api_start"]
        ),
        end_period=(
            config["api_end"]
        ),
    )


def export_result(
    tmp_path: Path,
    frequency: str,
):
    result = make_result(
        frequency=frequency,
    )

    output = (
        tmp_path
        / f"{frequency}.xlsx"
    )

    exported = (
        BCRPExcelExporter
        .export(
            result,
            output,
        )
    )

    assert exported == output
    assert output.exists()

    workbook = load_workbook(
        output,
    )

    return (
        result,
        workbook,
    )


def read_headers(
    worksheet,
) -> list[object]:
    return [
        worksheet.cell(
            row=2,
            column=column,
        ).value
        for column
        in range(
            1,
            worksheet.max_column
            + 1,
        )
    ]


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


def find_validation_value(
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
        f"la validación: {key}"
    )


def test_export_creates_all_expected_sheets(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path,
            "mensual",
        )
    )

    assert (
        workbook.sheetnames
        == [
            "ORIGINAL_BCRP",
            "APLANADO",
            "METADATOS",
            "VALIDACION",
        ]
    )


def test_daily_export_preserves_day_granularity(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path,
            "diaria",
        )
    )

    worksheet = (
        workbook["APLANADO"]
    )

    assert read_headers(
        worksheet
    ) == [
        "Categoria",
        "Fecha",
        "año",
        "mes",
        "día",
        "Dataset diario",
    ]

    assert (
        normalize_excel_date(
            worksheet["B3"].value
        )
        == date(
            2026,
            9,
            1,
        )
    )

    assert (
        worksheet["C3"].value
        == 2026
    )

    assert (
        worksheet["D3"].value
        == 9
    )

    assert (
        worksheet["E3"].value
        == 1
    )

    assert (
        worksheet["F3"].value
        == 10.5
    )


def test_monthly_export_preserves_month_granularity(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path,
            "mensual",
        )
    )

    worksheet = (
        workbook["APLANADO"]
    )

    assert read_headers(
        worksheet
    ) == [
        "Categoria",
        "Fecha",
        "año",
        "mes",
        "Dataset mensual",
    ]

    assert (
        normalize_excel_date(
            worksheet["B3"].value
        )
        == date(
            2024,
            1,
            31,
        )
    )

    assert (
        worksheet["C3"].value
        == 2024
    )

    assert (
        worksheet["D3"].value
        == 1
    )

    assert (
        worksheet["E3"].value
        == 20.5
    )


def test_quarterly_export_preserves_quarter_granularity(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path,
            "trimestral",
        )
    )

    worksheet = (
        workbook["APLANADO"]
    )

    assert read_headers(
        worksheet
    ) == [
        "Categoria",
        "Fecha",
        "año",
        "trimestre",
        "Dataset trimestral",
    ]

    assert (
        normalize_excel_date(
            worksheet["B3"].value
        )
        == date(
            2024,
            3,
            31,
        )
    )

    assert (
        worksheet["C3"].value
        == 2024
    )

    assert (
        worksheet["D3"].value
        == 1
    )

    assert (
        worksheet["E3"].value
        == 30.5
    )


def test_annual_export_does_not_invent_month_column(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path,
            "anual",
        )
    )

    worksheet = (
        workbook["APLANADO"]
    )

    assert read_headers(
        worksheet
    ) == [
        "Categoria",
        "Fecha",
        "año",
        "Dataset anual",
    ]

    assert (
        normalize_excel_date(
            worksheet["B3"].value
        )
        == date(
            2023,
            12,
            31,
        )
    )

    assert (
        worksheet["C3"].value
        == 2023
    )

    assert (
        worksheet["D3"].value
        == 40.5
    )


def test_export_records_correct_temporal_convention(
    tmp_path,
):
    expected = {
        "diaria": (
            "Fecha diaria real "
            "publicada por BCRP"
        ),
        "mensual": (
            "Último día del mes "
            "como convención mensual"
        ),
        "trimestral": (
            "Último día del trimestre "
            "como convención trimestral"
        ),
        "anual": (
            "31 de diciembre "
            "como convención anual"
        ),
    }

    for (
        frequency,
        convention,
    ) in expected.items():
        _, workbook = (
            export_result(
                tmp_path,
                frequency,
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
                "Convención temporal",
            )
            == convention
        )


def test_original_sheet_preserves_source_period(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path,
            "trimestral",
        )
    )

    worksheet = (
        workbook[
            "ORIGINAL_BCRP"
        ]
    )

    assert (
        worksheet["A3"].value
        == "T1.24"
    )

    assert (
        worksheet["A4"].value
        == "T2.24"
    )


def test_validation_sheet_reports_global_ok(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path,
            "diaria",
        )
    )

    worksheet = (
        workbook[
            "VALIDACION"
        ]
    )

    assert (
        find_validation_value(
            worksheet,
            "ESTADO GLOBAL",
        )
        == "OK"
    )

def test_metadata_records_full_source_and_available_range(
    tmp_path,
):
    _, workbook = (
        export_result(
            tmp_path,
            "mensual",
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
            "Banco Central de Reserva "
            "del Perú (BCRP)"
        )
    )

    assert (
        find_metadata_value(
            worksheet,
            "Ruta de origen",
        )
        == (
            "Consulta de Series >> "
            "Por Categoría >> "
            "Grupo de prueba >> "
            "Categoría de prueba >> "
            "Mensuales >> "
            "Dataset mensual - (1 serie)"
        )
    )

    assert (
        find_metadata_value(
            worksheet,
            "Inicio disponible",
        )
        == "2000-1"
    )

    assert (
        find_metadata_value(
            worksheet,
            "Fin disponible",
        )
        == "2025-12"
    )

    assert (
        find_metadata_value(
            worksheet,
            "Periodo API inicial",
        )
        == "2024-1"
    )

    assert (
        find_metadata_value(
            worksheet,
            "Periodo API final",
        )
        == "2024-2"
    )