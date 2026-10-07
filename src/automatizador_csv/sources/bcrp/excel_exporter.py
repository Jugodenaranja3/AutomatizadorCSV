from __future__ import annotations

from decimal import (
    Decimal,
    InvalidOperation,
)
from pathlib import Path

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

from .pipeline import (
    BCRPPipeline,
    BCRPPipelineResult,
)
from .time_normalizer import (
    BCRPTimeNormalizer,
)


class BCRPExcelExporter:
    """
    Genera el archivo Excel final del
    pipeline BCRP.

    Frecuencias soportadas actualmente:

    - mensual;
    - anual.

    Hojas:

    - ORIGINAL_BCRP
    - APLANADO
    - METADATOS
    - VALIDACION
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
        result: BCRPPipelineResult,
        output_path: str | Path,
    ) -> Path:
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
            "ORIGINAL_BCRP"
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

    @classmethod
    def _write_original(
        cls,
        ws,
        result: BCRPPipelineResult,
    ) -> None:
        """
        Conserva la representación obtenida
        desde BCRP antes del aplanado.

        El orden temporal se determina según
        la frecuencia real del dataset.
        """

        api = result.api_result

        frequency = (
            result.dataset.frequency
            .strip()
            .casefold()
        )

        codes = list(
            api.requested_codes
        )

        series_by_code = {
            series.code: series
            for series
            in api.series
        }

        ws.cell(
            row=1,
            column=1,
            value="Periodo",
        )

        for column, code in enumerate(
            codes,
            start=2,
        ):
            ws.cell(
                row=1,
                column=column,
                value=code,
            )

        ws.cell(
            row=2,
            column=1,
            value="Nombre serie",
        )

        for column, code in enumerate(
            codes,
            start=2,
        ):
            ws.cell(
                row=2,
                column=column,
                value=(
                    series_by_code[
                        code
                    ].name
                ),
            )

        ordered_periods = sorted(
            api.periods,
            key=lambda period: (
                BCRPTimeNormalizer
                .normalize(
                    period.period,
                    frequency=frequency,
                )
                .date
            ),
        )

        for (
            row_index,
            period,
        ) in enumerate(
            ordered_periods,
            start=3,
        ):
            ws.cell(
                row=row_index,
                column=1,
                value=period.period,
            )

            for (
                column,
                code,
            ) in enumerate(
                codes,
                start=2,
            ):
                raw = (
                    period.values.get(
                        code
                    )
                )

                value = (
                    cls._to_excel_value(
                        raw
                    )
                )

                cell = ws.cell(
                    row=row_index,
                    column=column,
                    value=value,
                )

                if isinstance(
                    value,
                    (
                        int,
                        float,
                        Decimal,
                    ),
                ):
                    cell.number_format = (
                        "0.###############"
                    )

        cls._style_header_row(
            ws,
            row=1,
        )

        cls._style_subheader_row(
            ws,
            row=2,
        )

        ws.freeze_panes = "B3"

        if ws.max_row >= 3:
            ws.auto_filter.ref = (
                f"A2:"
                f"{get_column_letter(
                    ws.max_column
                )}"
                f"{ws.max_row}"
            )

        ws.column_dimensions[
            "A"
        ].width = 16

        for column in range(
            2,
            ws.max_column + 1,
        ):
            letter = (
                get_column_letter(
                    column
                )
            )

            ws.column_dimensions[
                letter
            ].width = 18

        ws.row_dimensions[
            2
        ].height = 55

        for cell in ws[2]:
            cell.alignment = (
                Alignment(
                    wrap_text=True,
                    vertical="top",
                )
            )

    @staticmethod
    def _to_excel_value(
        raw: str | None,
    ):
        """
        Convierte valores numéricos BCRP
        a números Excel cuando es posible.

        Los valores no numéricos se conservan
        exactamente como fueron entregados.
        """

        if raw is None:
            return None

        value = str(
            raw
        ).strip()

        if not value:
            return None

        try:
            return Decimal(
                value
            )

        except InvalidOperation:
            return value

    @staticmethod
    def _build_measure_column_name(
        title: str,
    ) -> str:
        """
        Construye el nombre empresarial
        de la medida.

        Patrón ya validado:

        Tasas de interés de bonos
        del gobierno peruano
            ↓
        Tasas_interes

        Para otros datasets se conserva
        el título hasta disponer de una
        regla empresarial validada.
        """

        normalized = " ".join(
            title.split()
        ).casefold()

        if normalized.startswith(
            "tasas de interés"
        ):
            return "Tasas_interes"

        return title

    @classmethod
    def _write_flattened(
        cls,
        ws,
        result: BCRPPipelineResult,
    ) -> None:
        """
        Escribe el dataset aplanado respetando
        la granularidad temporal real de BCRP.

        La jerarquía se conserva por posición:

        - Categoria;
        - Producto;
        - Subproducto;
        - Nivel 4..10.

        Los niveles idénticos en todas las series
        seleccionadas se promueven al título y se
        omiten como columnas repetitivas. Los
        niveles que varían mantienen su nombre
        jerárquico original; no se renombran por
        haber promovido un nivel anterior.
        """

        flattened = result.flattened

        frequency = (
            result.dataset.frequency
            .strip()
            .casefold()
        )

        supported_frequencies = {
            "diaria",
            "mensual",
            "trimestral",
            "anual",
        }

        if (
            frequency
            not in supported_frequencies
        ):
            raise ValueError(
                "Frecuencia BCRP "
                "no soportada para Excel: "
                f"{result.dataset.frequency}"
            )

        promoted_headers = {
            header
            for header, _
            in flattened.promoted_hierarchy
        }

        visible_hierarchy = [
            (index, header)
            for index, header
            in enumerate(
                flattened.hierarchy_headers
            )
            if header not in promoted_headers
        ]

        promoted_values = [
            value
            for _, value
            in flattened.promoted_hierarchy
        ]

        display_title = " - ".join(
            [
                flattened.title,
                *promoted_values,
            ]
        )

        ws.cell(
            row=1,
            column=1,
            value=display_title,
        )

        ws["A1"].font = Font(
            bold=True,
        )

        value_column_name = (
            cls._build_measure_column_name(
                flattened.title
            )
        )

        hierarchy_headers = [
            header
            for _, header
            in visible_hierarchy
        ]

        if frequency == "diaria":
            temporal_headers = [
                "Fecha",
                "año",
                "mes",
                "día",
            ]

        elif frequency == "mensual":
            temporal_headers = [
                "Fecha",
                "año",
                "mes",
            ]

        elif frequency == "trimestral":
            temporal_headers = [
                "Fecha",
                "año",
                "trimestre",
            ]

        else:
            temporal_headers = [
                "Fecha",
                "año",
            ]

        headers = [
            *hierarchy_headers,
            *temporal_headers,
            value_column_name,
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

        ordered_rows = sorted(
            flattened.rows,
            key=lambda row: (
                row.date,
                tuple(
                    value.casefold()
                    for value
                    in row.hierarchy
                ),
                row.series_code.casefold(),
            ),
        )

        date_column = (
            len(hierarchy_headers)
            + 1
        )

        value_column = len(headers)

        for (
            row_index,
            row,
        ) in enumerate(
            ordered_rows,
            start=3,
        ):
            hierarchy_values: list[
                object
            ] = [
                (
                    row.hierarchy[index]
                    if len(row.hierarchy) > index
                    else None
                )
                for index, _
                in visible_hierarchy
            ]

            values: list[object] = [
                *hierarchy_values,
                row.date,
                row.year,
            ]

            if frequency == "diaria":
                values.extend(
                    [
                        row.date.month,
                        row.date.day,
                    ]
                )

            elif frequency == "mensual":
                values.append(
                    row.month
                )

            elif frequency == "trimestral":
                quarter = (
                    (
                        row.date.month
                        - 1
                    )
                    // 3
                    + 1
                )

                values.append(
                    quarter
                )

            # En frecuencia anual no se agrega
            # mes porque BCRP no publica una
            # observación mensual.
            values.append(
                row.value
                if row.value is not None
                else None
            )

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

                if column == date_column:
                    cell.number_format = (
                        "yyyy/mm/dd"
                    )

                if column == value_column:
                    cell.number_format = (
                        "0.###############"
                    )

        cls._style_header_row(
            ws,
            row=2,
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
            "Categoria": 68,
            "Producto": 48,
            "Subproducto": 48,
            "Nivel 4": 42,
            "Nivel 5": 42,
            "Nivel 6": 42,
            "Nivel 7": 42,
            "Nivel 8": 42,
            "Nivel 9": 42,
            "Nivel 10": 42,
            "Fecha": 15,
            "año": 10,
            "mes": 10,
            "día": 10,
            "trimestre": 14,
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
                    24,
                )
            )

        for hierarchy_index in range(
            1,
            len(hierarchy_headers) + 1,
        ):
            for row_cells in ws.iter_rows(
                min_row=3,
                min_col=hierarchy_index,
                max_col=hierarchy_index,
            ):
                row_cells[0].alignment = Alignment(
                    wrap_text=True,
                    vertical="top",
                )

    @classmethod
    def _write_metadata(
        cls,
        ws,
        result: BCRPPipelineResult,
    ) -> None:
        dataset = result.dataset

        (
            available_start,
            available_end,
        ) = (
            BCRPPipeline
            .resolve_full_range(
                dataset
            )
        )

        frequency = (
            dataset.frequency
            .strip()
            .casefold()
        )

        temporal_conventions = {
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

        temporal_convention = (
            temporal_conventions.get(
                frequency,
                "No definida",
            )
        )

        general = [
            (
                "Fuente",
                (
                    "Banco Central de Reserva "
                    "del Perú (BCRP)"
                ),
            ),
            (
                "Nombre dataset",
                dataset.dataset_name,
            ),
            (
                "Frecuencia",
                dataset.frequency,
            ),
            (
                "URL origen",
                dataset.source_url,
            ),
            (
                "Ruta de origen",
                (
                    " >> ".join(
                        dataset.navigation_path
                    )
                    if dataset.navigation_path
                    else "No disponible"
                ),
            ),
            (
                "Inicio disponible",
                available_start,
            ),
            (
                "Fin disponible",
                available_end,
            ),
            (
                "Periodo API inicial",
                result.start_period,
            ),
            (
                "Periodo API final",
                result.end_period,
            ),
            (
                "Convención temporal",
                temporal_convention,
            ),
            (
                "Cantidad de series",
                dataset.series_count,
            ),
            (
                "Cantidad de lotes API",
                (
                    result.api_result
                    .batch_count
                ),
            ),
            (
                "Cantidad de periodos",
                (
                    result.api_result
                    .period_count
                ),
            ),
            (
                "Filas aplanadas",
                (
                    result.flattened
                    .row_count
                ),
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

        start_series_row = (
            len(general) + 4
        )

        headers = [
            "Código",
            "Nombre página",
            "Inicio disponible",
            "Fin disponible",
            "Última actualización",
            "URL serie",
        ]

        for (
            column,
            header,
        ) in enumerate(
            headers,
            start=1,
        ):
            ws.cell(
                row=(
                    start_series_row
                ),
                column=column,
                value=header,
            )

        cls._style_header_row(
            ws,
            row=start_series_row,
        )

        for (
            row_index,
            series,
        ) in enumerate(
            dataset.series,
            start=(
                start_series_row
                + 1
            ),
        ):
            values = [
                series.code,
                series.name,
                series.start_period,
                series.end_period,
                series.last_update,
                series.result_url,
            ]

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

        widths = {
            "A": 25,
            "B": 60,
            "C": 18,
            "D": 18,
            "E": 22,
            "F": 75,
        }

        for (
            column,
            width,
        ) in widths.items():
            ws.column_dimensions[
                column
            ].width = width

        ws.freeze_panes = (
            f"A{start_series_row + 1}"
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
        result: BCRPPipelineResult,
    ) -> None:
        expected_rows = (
            result.api_result
            .series_count
            * result.api_result
            .period_count
        )

        missing_values = sum(
            1
            for row
            in result.flattened.rows
            if row.value is None
        )

        unique_codes = len(
            set(
                result.api_result
                .requested_codes
            )
        )

        checks = [
            (
                "Series descubiertas",
                (
                    result.dataset
                    .series_count
                ),
                (
                    result.api_result
                    .series_count
                ),
                (
                    "OK"
                    if (
                        result.dataset
                        .series_count
                        ==
                        result.api_result
                        .series_count
                    )
                    else "ERROR"
                ),
            ),
            (
                "Códigos únicos",
                (
                    result.api_result
                    .series_count
                ),
                unique_codes,
                (
                    "OK"
                    if (
                        unique_codes
                        ==
                        result.api_result
                        .series_count
                    )
                    else "ERROR"
                ),
            ),
            (
                "Filas esperadas",
                expected_rows,
                (
                    result.flattened
                    .row_count
                ),
                (
                    "OK"
                    if (
                        expected_rows
                        ==
                        result.flattened
                        .row_count
                    )
                    else "ERROR"
                ),
            ),
            (
                "Valores ausentes",
                0,
                missing_values,
                (
                    "OK"
                    if (
                        missing_values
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

        ws.cell(
            row=len(
                checks
            ) + 3,
            column=1,
            value="ESTADO GLOBAL",
        )

        ws.cell(
            row=len(
                checks
            ) + 3,
            column=2,
            value=(
                "ERROR"
                if error_exists
                else "OK"
            ),
        )

        ws.column_dimensions[
            "A"
        ].width = 28

        ws.column_dimensions[
            "B"
        ].width = 18

        ws.column_dimensions[
            "C"
        ].width = 18

        ws.column_dimensions[
            "D"
        ].width = 18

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