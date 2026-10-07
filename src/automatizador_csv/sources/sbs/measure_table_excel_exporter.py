from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from openpyxl import Workbook
from openpyxl.styles import (
    Alignment,
    Border,
    Font,
    PatternFill,
    Side,
)
from openpyxl.utils import (
    get_column_letter,
)

from .models import (
    SBSMeasureFlattenedDataset,
    SBSMeasureTableReport,
)
if TYPE_CHECKING:
    from .pipeline import (
        SBSPipelineResult,
    )


class SBSMeasureTableExcelExporter:
    """
    Exportador Excel para la familia SBS:

        jerarquía × medidas

    Primera estructura validada:

        B-2311

    Hojas:

        ORIGINAL_SBS
        APLANADO
        METADATOS
        VALIDACION

    No reemplaza al SBSExcelExporter usado
    por la familia sector × entidad.
    """

    HEADER_FILL = PatternFill(
        "solid",
        fgColor="D9EAF7",
    )

    SUBHEADER_FILL = PatternFill(
        "solid",
        fgColor="EAF2F8",
    )

    HEADER_FONT = Font(
        bold=True,
        color="1F1F1F",
    )

    THIN_BORDER = Border(
        bottom=Side(
            style="thin",
            color="B7B7B7",
        )
    )

    @classmethod
    def export(
        cls,
        result: SBSPipelineResult,
        output_path: str | Path,
    ) -> Path:
        cls._validate_result_family(
            result
        )

        output_path = Path(
            output_path
        )

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        wb = Workbook()

        ws_original = wb.active
        ws_original.title = (
            "ORIGINAL_SBS"
        )

        ws_flat = wb.create_sheet(
            "APLANADO"
        )

        ws_meta = wb.create_sheet(
            "METADATOS"
        )

        ws_validation = (
            wb.create_sheet(
                "VALIDACION"
            )
        )

        cls._write_original(
            ws_original,
            result,
        )

        cls._write_flattened(
            ws_flat,
            result,
        )

        cls._write_metadata(
            ws_meta,
            result,
        )

        cls._write_validation(
            ws_validation,
            result,
        )

        wb.save(
            output_path
        )

        return output_path

    @staticmethod
    def _validate_result_family(
        result: SBSPipelineResult,
    ) -> None:
        if not isinstance(
            result.flattened,
            SBSMeasureFlattenedDataset,
        ):
            raise ValueError(
                "SBSMeasureTableExcelExporter "
                "requiere un resultado de la "
                "familia measure_table."
            )

        if not all(
            isinstance(
                report,
                SBSMeasureTableReport,
            )
            for report
            in result.reports
        ):
            raise ValueError(
                "Los reportes SBS no pertenecen "
                "a la familia measure_table."
            )

    @classmethod
    def _write_original(
        cls,
        ws,
        result: SBSPipelineResult,
    ) -> None:
        """
        Reconstruye cada tabla original SBS.

        No intenta combinar los meses bajo
        una única matriz porque históricamente
        SBS puede cambiar categorías o medidas.
        """

        reports_by_period = (
            cls._index_reports(
                result.reports
            )
        )

        resources = sorted(
            result.resources,
            key=lambda resource: (
                resource.year,
                resource.month,
            ),
        )

        current_row = 1

        for resource in resources:
            period = resource.period

            report = (
                reports_by_period.get(
                    period
                )
            )

            if report is None:
                raise ValueError(
                    "No existe reporte SBS "
                    "para el recurso "
                    f"{period}."
                )

            ws.cell(
                row=current_row,
                column=1,
                value=report.title,
            )

            ws.cell(
                row=current_row,
                column=1,
            ).font = Font(
                bold=True,
            )

            current_row += 1

            metadata_values = [
                "Periodo",
                period,
                "Fecha",
                report.report_date,
                "Código",
                (
                    report.report_code
                    or resource.report_code
                ),
                "Archivo",
                resource.filename,
            ]

            for (
                column,
                value,
            ) in enumerate(
                metadata_values,
                start=1,
            ):
                cell = ws.cell(
                    row=current_row,
                    column=column,
                    value=value,
                )

                if (
                    column == 4
                    and value is not None
                ):
                    cell.number_format = (
                        "yyyy/mm/dd"
                    )

            cls._style_subheader_row(
                ws,
                row=current_row,
            )

            current_row += 1

            secondary_metadata = [
                "Unidad general",
                report.report_unit,
                "Hoja",
                report.sheet_name,
                "URL recurso",
                resource.url,
            ]

            for (
                column,
                value,
            ) in enumerate(
                secondary_metadata,
                start=1,
            ):
                ws.cell(
                    row=current_row,
                    column=column,
                    value=value,
                )

            current_row += 2

            header_row = (
                current_row
            )

            ws.cell(
                row=header_row,
                column=1,
                value="Categoría",
            )

            for (
                column,
                measure,
            ) in enumerate(
                report.measures,
                start=2,
            ):
                ws.cell(
                    row=header_row,
                    column=column,
                    value=measure.name,
                )

            cls._style_header_row(
                ws,
                row=header_row,
            )

            current_row += 1

            source_rows = (
                cls._reconstruct_source_rows(
                    report
                )
            )

            for (
                observation,
                values,
            ) in source_rows:
                label = (
                    " " * (
                        observation
                        .source_indent
                    )
                    + observation.category
                )

                ws.cell(
                    row=current_row,
                    column=1,
                    value=label,
                )

                for (
                    column,
                    value,
                ) in enumerate(
                    values,
                    start=2,
                ):
                    cell = ws.cell(
                        row=current_row,
                        column=column,
                        value=value,
                    )

                    if value is not None:
                        cell.number_format = (
                            "0.###############"
                        )

                current_row += 1

            if report.notes:
                current_row += 1

                ws.cell(
                    row=current_row,
                    column=1,
                    value="NOTAS",
                )

                cls._style_subheader_row(
                    ws,
                    row=current_row,
                )

                current_row += 1

                for note in report.notes:
                    ws.cell(
                        row=current_row,
                        column=1,
                        value=note,
                    )

                    current_row += 1

            current_row += 2

        ws.column_dimensions[
            "A"
        ].width = 72

        max_measure_count = max(
            (
                report.measure_count
                for report
                in result.reports
            ),
            default=0,
        )

        for column in range(
            2,
            max_measure_count + 2,
        ):
            letter = (
                get_column_letter(
                    column
                )
            )

            ws.column_dimensions[
                letter
            ].width = 28

        for row in ws.iter_rows():
            for cell in row:
                cell.alignment = (
                    Alignment(
                        vertical="top",
                        wrap_text=True,
                    )
                )

    @classmethod
    def _reconstruct_source_rows(
        cls,
        report: SBSMeasureTableReport,
    ):
        """
        El parser measure_table emite las
        observaciones en orden:

            fila fuente
                ×
            medidas del encabezado

        Este método valida esa relación antes
        de reconstruir ORIGINAL_SBS.
        """

        measure_count = (
            report.measure_count
        )

        if measure_count <= 0:
            raise ValueError(
                "El reporte SBS no contiene "
                "medidas para reconstruir."
            )

        observations = (
            report.observations
        )

        if (
            len(observations)
            % measure_count
            != 0
        ):
            raise ValueError(
                "Las observaciones SBS no "
                "pueden reconstruirse como "
                "filas fuente completas."
            )

        expected_measures = [
            measure.name
            for measure
            in report.measures
        ]

        result = []

        for start in range(
            0,
            len(observations),
            measure_count,
        ):
            chunk = observations[
                start:
                start + measure_count
            ]

            first = chunk[0]

            identity = (
                first.category,
                first.category_level,
                first.source_indent,
                first.credit_type,
                first.sector,
                first.subsector,
                first.is_total,
            )

            for observation in chunk:
                current_identity = (
                    observation.category,
                    observation.category_level,
                    observation.source_indent,
                    observation.credit_type,
                    observation.sector,
                    observation.subsector,
                    observation.is_total,
                )

                if (
                    current_identity
                    != identity
                ):
                    raise ValueError(
                        "Las observaciones SBS "
                        "de una misma fila fuente "
                        "no comparten jerarquía."
                    )

            actual_measures = [
                observation.measure
                for observation
                in chunk
            ]

            if (
                actual_measures
                != expected_measures
            ):
                raise ValueError(
                    "El orden de medidas SBS "
                    "no coincide con el "
                    "encabezado del reporte."
                )

            values = [
                observation.value
                for observation
                in chunk
            ]

            result.append(
                (
                    first,
                    values,
                )
            )

        return result

    @classmethod
    def _write_flattened(
        cls,
        ws,
        result: SBSPipelineResult,
    ) -> None:
        flattened = (
            result.flattened
        )

        ws.cell(
            row=1,
            column=1,
            value=flattened.title,
        )

        ws["A1"].font = Font(
            bold=True,
        )

        headers = [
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

        for (
            column,
            header,
        ) in enumerate(
            headers,
            start=1,
        ):
            ws.cell(
                row=2,
                column=column,
                value=header,
            )

        cls._style_header_row(
            ws,
            row=2,
        )

        for (
            row_index,
            row,
        ) in enumerate(
            flattened.rows,
            start=3,
        ):
            values = [
                row.category,
                row.category_level,
                row.credit_type,
                row.sector,
                row.subsector,
                row.measure,
                row.value,
                row.unit,
                row.date,
                row.year,
                row.month,
                row.is_total,
                row.source_indent,
                row.report_code,
                row.original_period,
                row.resource_filename,
                row.resource_url,
            ]

            for (
                column,
                value,
            ) in enumerate(
                values,
                start=1,
            ):
                cell = ws.cell(
                    row=row_index,
                    column=column,
                    value=value,
                )

                if column == 9:
                    cell.number_format = (
                        "yyyy/mm/dd"
                    )

                if (
                    column == 7
                    and value is not None
                ):
                    cell.number_format = (
                        "0.###############"
                    )

        ws.freeze_panes = "A3"

        if ws.max_row >= 3:
            last_column = (
                get_column_letter(
                    len(headers)
                )
            )

            ws.auto_filter.ref = (
                f"A2:"
                f"{last_column}"
                f"{ws.max_row}"
            )

        widths = {
            "Categoría": 65,
            "Nivel jerárquico": 20,
            "Tipo de crédito": 65,
            "Sector": 55,
            "Subsector": 55,
            "Medida": 38,
            "Valor": 22,
            "Unidad": 24,
            "Fecha": 15,
            "año": 10,
            "mes": 10,
            "Es total": 12,
            "Indentación origen": 20,
            "Código reporte": 18,
            "Periodo original": 18,
            "Archivo recurso": 28,
            "URL recurso": 75,
        }

        for (
            column_index,
            header,
        ) in enumerate(
            headers,
            start=1,
        ):
            letter = (
                get_column_letter(
                    column_index
                )
            )

            ws.column_dimensions[
                letter
            ].width = (
                widths.get(
                    header,
                    22,
                )
            )

        for row_cells in ws.iter_rows(
            min_row=3,
            min_col=1,
            max_col=6,
        ):
            for cell in row_cells:
                cell.alignment = (
                    Alignment(
                        vertical="top",
                        wrap_text=True,
                    )
                )

    @classmethod
    def _write_metadata(
        cls,
        ws,
        result: SBSPipelineResult,
    ) -> None:
        flattened = (
            result.flattened
        )

        discovery = (
            result.discovery
        )

        missing_periods_text = (
            ", ".join(
                result.missing_periods
            )
            if result.missing_periods
            else "Ninguno"
        )

        general = [
            (
                "Fuente",
                (
                    "Superintendencia de Banca, "
                    "Seguros y AFP (SBS)"
                ),
            ),
            (
                "Código reporte",
                flattened.report_code,
            ),
            (
                "Nombre dataset",
                flattened.title,
            ),
            (
                "Frecuencia",
                flattened.frequency,
            ),
            (
                "Ruta de origen",
                (
                    " >> ".join(
                        discovery.navigation_path
                    )
                    if discovery.navigation_path
                    else "No disponible"
                ),
            ),
            (
                "Familia estructural",
                "measure_table",
            ),
            (
                "URL origen",
                flattened.source_url,
            ),
            (
                "Periodo solicitado inicial",
                result.start_period,
            ),
            (
                "Periodo solicitado final",
                result.end_period,
            ),
            (
                "Inicio disponible",
                discovery.start_period,
            ),
            (
                "Fin disponible",
                discovery.end_period,
            ),
            (
                "Convención temporal",
                (
                    "Fecha de cierre publicada "
                    "dentro de cada XLS oficial SBS"
                ),
            ),
            (
                "Cantidad de recursos",
                result.resource_count,
            ),
            (
                "Cantidad de reportes",
                result.report_count,
            ),
            (
                "Periodos no publicados",
                missing_periods_text,
            ),
            (
                "Cantidad periodos no publicados",
                len(
                    result.missing_periods
                ),
            ),
            (
                "Observaciones parser",
                result.observation_count,
            ),
            (
                "Filas aplanadas",
                flattened.row_count,
            ),
            (
                "Valores ausentes",
                flattened.missing_values,
            ),
        ]

        ws["A1"] = (
            "METADATOS GENERALES"
        )

        cls._style_header_row(
            ws,
            row=1,
        )

        for (
            index,
            (
                key,
                value,
            ),
        ) in enumerate(
            general,
            start=2,
        ):
            ws.cell(
                row=index,
                column=1,
                value=key,
            )

            ws.cell(
                row=index,
                column=2,
                value=value,
            )

        start_resource_row = (
            len(general) + 4
        )

        headers = [
            "Periodo",
            "Mes",
            "Archivo",
            "Fecha interna",
            "Hoja",
            "Unidad general",
            "Medidas",
            "Filas estadísticas",
            "Observaciones",
            "Valores ausentes",
            "Notas",
            "URL recurso",
        ]

        for (
            column,
            header,
        ) in enumerate(
            headers,
            start=1,
        ):
            ws.cell(
                row=start_resource_row,
                column=column,
                value=header,
            )

        cls._style_header_row(
            ws,
            row=start_resource_row,
        )

        reports_by_period = (
            cls._index_reports(
                result.reports
            )
        )

        ordered_resources = sorted(
            result.resources,
            key=lambda resource: (
                resource.year,
                resource.month,
            ),
        )

        for (
            row_index,
            resource,
        ) in enumerate(
            ordered_resources,
            start=(
                start_resource_row + 1
            ),
        ):
            report = (
                reports_by_period.get(
                    resource.period
                )
            )

            if report is None:
                raise ValueError(
                    "No existe reporte SBS "
                    "para el recurso "
                    f"{resource.period}."
                )

            values = [
                resource.period,
                resource.month_name,
                resource.filename,
                report.report_date,
                report.sheet_name,
                report.report_unit,
                report.measure_count,
                report.statistical_row_count,
                report.observation_count,
                report.missing_values,
                len(report.notes),
                resource.url,
            ]

            for (
                column,
                value,
            ) in enumerate(
                values,
                start=1,
            ):
                cell = ws.cell(
                    row=row_index,
                    column=column,
                    value=value,
                )

                if column == 4:
                    cell.number_format = (
                        "yyyy/mm/dd"
                    )

        widths = {
            "A": 28,
            "B": 18,
            "C": 30,
            "D": 18,
            "E": 14,
            "F": 25,
            "G": 14,
            "H": 20,
            "I": 18,
            "J": 18,
            "K": 12,
            "L": 75,
        }

        for (
            column,
            width,
        ) in widths.items():
            ws.column_dimensions[
                column
            ].width = width

        ws.freeze_panes = (
            f"A{start_resource_row + 1}"
        )

        for row in ws.iter_rows():
            for cell in row:
                cell.alignment = (
                    Alignment(
                        vertical="top",
                        wrap_text=True,
                    )
                )

    @classmethod
    def _write_validation(
        cls,
        ws,
        result: SBSPipelineResult,
    ) -> None:
        expected_periods = (
            cls._count_requested_periods(
                result.start_period,
                result.end_period,
            )
        )

        unique_resource_periods = len(
            {
                resource.period
                for resource
                in result.resources
            }
        )

        covered_periods = (
            result.resource_count
            + len(
                result.missing_periods
            )
        )

        structural_observations = sum(
            (
                report
                .statistical_row_count
                * report.measure_count
            )
            for report
            in result.reports
        )

        checks = [
            (
                "Reportes por recurso",
                result.resource_count,
                result.report_count,
                (
                    "OK"
                    if (
                        result.resource_count
                        == result.report_count
                    )
                    else "ERROR"
                ),
            ),
            (
                "Recursos únicos",
                result.resource_count,
                unique_resource_periods,
                (
                    "OK"
                    if (
                        result.resource_count
                        == unique_resource_periods
                    )
                    else "ERROR"
                ),
            ),
            (
                "Cobertura del rango",
                expected_periods,
                covered_periods,
                (
                    "OK"
                    if (
                        expected_periods
                        == covered_periods
                    )
                    else "ERROR"
                ),
            ),
            (
                "Observaciones estructurales",
                structural_observations,
                result.observation_count,
                (
                    "OK"
                    if (
                        structural_observations
                        == result.observation_count
                    )
                    else "ERROR"
                ),
            ),
            (
                "Filas aplanadas",
                result.observation_count,
                result.flattened.row_count,
                (
                    "OK"
                    if (
                        result.observation_count
                        == result.flattened.row_count
                    )
                    else "ERROR"
                ),
            ),
            (
                "Periodos no publicados",
                0,
                len(
                    result.missing_periods
                ),
                (
                    "OK"
                    if not (
                        result.missing_periods
                    )
                    else "ADVERTENCIA"
                ),
            ),
            (
                "Valores ausentes",
                0,
                result.flattened.missing_values,
                (
                    "OK"
                    if (
                        result.flattened
                        .missing_values
                        == 0
                    )
                    else "ADVERTENCIA"
                ),
            ),
        ]

        headers = [
            "Validación",
            "Esperado",
            "Obtenido",
            "Estado",
        ]

        for (
            column,
            header,
        ) in enumerate(
            headers,
            start=1,
        ):
            ws.cell(
                row=1,
                column=column,
                value=header,
            )

        cls._style_header_row(
            ws,
            row=1,
        )

        for (
            row_index,
            values,
        ) in enumerate(
            checks,
            start=2,
        ):
            for (
                column,
                value,
            ) in enumerate(
                values,
                start=1,
            ):
                ws.cell(
                    row=row_index,
                    column=column,
                    value=value,
                )

        error_exists = any(
            status == "ERROR"
            for (
                _,
                _,
                _,
                status,
            ) in checks
        )

        global_row = (
            len(checks) + 3
        )

        ws.cell(
            row=global_row,
            column=1,
            value="ESTADO GLOBAL",
        )

        ws.cell(
            row=global_row,
            column=2,
            value=(
                "ERROR"
                if error_exists
                else "OK"
            ),
        )

        ws.column_dimensions[
            "A"
        ].width = 32

        ws.column_dimensions[
            "B"
        ].width = 18

        ws.column_dimensions[
            "C"
        ].width = 18

        ws.column_dimensions[
            "D"
        ].width = 18

    @staticmethod
    def _index_reports(
        reports,
    ):
        result = {}

        for report in reports:
            period = (
                f"{report.report_date.year}-"
                f"{report.report_date.month:02d}"
            )

            if period in result:
                raise ValueError(
                    "Existe más de un reporte "
                    "SBS para el periodo "
                    f"{period}."
                )

            result[
                period
            ] = report

        return result

    @staticmethod
    def _count_requested_periods(
        start_period: str,
        end_period: str,
    ) -> int:
        try:
            (
                start_year_text,
                start_month_text,
            ) = start_period.split(
                "-",
                maxsplit=1,
            )

            (
                end_year_text,
                end_month_text,
            ) = end_period.split(
                "-",
                maxsplit=1,
            )

            start_year = int(
                start_year_text
            )

            start_month = int(
                start_month_text
            )

            end_year = int(
                end_year_text
            )

            end_month = int(
                end_month_text
            )

        except (
            ValueError,
            AttributeError,
        ) as exc:
            raise ValueError(
                "No fue posible calcular "
                "la cantidad de periodos "
                "del rango SBS."
            ) from exc

        start_index = (
            start_year * 12
            + start_month
        )

        end_index = (
            end_year * 12
            + end_month
        )

        count = (
            end_index
            - start_index
            + 1
        )

        if count < 1:
            raise ValueError(
                "El rango SBS del Excel "
                "es inválido."
            )

        return count

    @classmethod
    def _style_header_row(
        cls,
        ws,
        row: int,
    ) -> None:
        for cell in ws[row]:
            if cell.value is None:
                continue

            cell.fill = (
                cls.HEADER_FILL
            )

            cell.font = (
                cls.HEADER_FONT
            )

            cell.border = (
                cls.THIN_BORDER
            )

            cell.alignment = (
                Alignment(
                    horizontal="center",
                    vertical="center",
                    wrap_text=True,
                )
            )

    @classmethod
    def _style_subheader_row(
        cls,
        ws,
        row: int,
    ) -> None:
        for cell in ws[row]:
            if cell.value is None:
                continue

            cell.fill = (
                cls.SUBHEADER_FILL
            )

            cell.font = Font(
                bold=True,
            )

            cell.border = (
                cls.THIN_BORDER
            )

            cell.alignment = (
                Alignment(
                    vertical="top",
                    wrap_text=True,
                )
            )