from __future__ import annotations

from datetime import date
from decimal import (
    Decimal,
    InvalidOperation,
)
from pathlib import Path
import re
import unicodedata

import xlrd

from .exceptions import (
    SBSParseError,
)
from .models import (
    SBSMeasure,
    SBSMeasureObservation,
    SBSMeasureTableReport,
)


class SBSMeasureTableParser:
    """
    Parser para reportes SBS cuya estructura
    consiste en:

        jerarquía de filas × medidas

    Primera estructura validada:

        B-2311
        Créditos Directos y Número de
        Deudores de la Banca Múltiple
        por Tipo de Crédito y Sector Económico.

    Este parser NO reemplaza a SBSXlsParser.

    SBSXlsParser continúa encargado de la
    familia:

        sector × entidad

    utilizada actualmente por C-1216.
    """

    SOURCE = "SBS"

    REPORT_CODE_PATTERN = re.compile(
        r"([A-Za-z]{1,6}-\d{3,6})"
    )

    @classmethod
    def parse(
        cls,
        path: str | Path,
    ) -> SBSMeasureTableReport:
        source_path = Path(
            path
        )

        if not source_path.exists():
            raise SBSParseError(
                "No existe el archivo SBS: "
                f"{source_path}"
            )

        if (
            source_path.suffix
            .casefold()
            != ".xls"
        ):
            raise SBSParseError(
                "El parser de tablas de "
                "medidas SBS espera un "
                "archivo .xls."
            )

        try:
            workbook = (
                xlrd.open_workbook(
                    source_path
                )
            )

        except (
            OSError,
            xlrd.XLRDError,
        ) as exc:
            raise SBSParseError(
                "No fue posible abrir "
                "el archivo XLS de SBS."
            ) from exc

        if workbook.nsheets == 0:
            raise SBSParseError(
                "El archivo SBS no "
                "contiene hojas."
            )

        sheet = (
            workbook
            .sheet_by_index(0)
        )

        return cls._parse_sheet(
            workbook=workbook,
            sheet=sheet,
            source_path=source_path,
        )

    @classmethod
    def _parse_sheet(
        cls,
        *,
        workbook,
        sheet,
        source_path: Path,
    ) -> SBSMeasureTableReport:
        header_row = (
            cls._find_header_row(
                sheet
            )
        )

        title = (
            cls._find_title(
                sheet=sheet,
                header_row=header_row,
            )
        )

        report_date = (
            cls._find_report_date(
                workbook=workbook,
                sheet=sheet,
                header_row=header_row,
            )
        )

        report_unit = (
            cls._find_report_unit(
                sheet=sheet,
                header_row=header_row,
            )
        )

        measures = (
            cls._extract_measures(
                sheet=sheet,
                header_row=header_row,
                report_unit=report_unit,
            )
        )

        if not measures:
            raise SBSParseError(
                "No se encontraron medidas "
                "estadísticas en el reporte SBS."
            )

        data_rows = (
            cls._find_data_rows(
                sheet=sheet,
                header_row=header_row,
                measures=measures,
            )
        )

        if not data_rows:
            raise SBSParseError(
                "No se encontraron filas "
                "estadísticas en la tabla SBS."
            )

        observations = (
            cls._extract_observations(
                sheet=sheet,
                data_rows=data_rows,
                measures=measures,
            )
        )

        notes = (
            cls._extract_notes(
                sheet=sheet,
                data_rows=data_rows,
            )
        )

        report_code = (
            cls._extract_report_code(
                source_path.name
            )
        )

        return SBSMeasureTableReport(
            source=cls.SOURCE,
            report_code=report_code,
            title=title,
            report_date=report_date,
            report_unit=report_unit,
            sheet_name=sheet.name,
            measures=measures,
            observations=observations,
            notes=notes,
            source_path=str(
                source_path.resolve()
            ),
        )

    @classmethod
    def _find_header_row(
        cls,
        sheet,
    ) -> int:
        """
        B-2311 no posee texto en la primera
        celda de su fila de encabezados.

        Por ello se detecta la fila mediante
        las medidas que SBS publica, sin
        depender del número de fila.
        """

        for row_index in range(
            sheet.nrows
        ):
            headers = [
                cls._clean_text(
                    sheet.cell_value(
                        row_index,
                        column_index,
                    )
                )
                for column_index
                in range(
                    1,
                    sheet.ncols,
                )
            ]

            normalized_headers = [
                cls._normalize_text(
                    header
                )
                for header
                in headers
                if header
            ]

            if (
                len(normalized_headers)
                < 3
            ):
                continue

            has_debtors = any(
                "numero de deudores"
                in header
                for header
                in normalized_headers
            )

            has_total_credit = any(
                "total creditos"
                in header
                for header
                in normalized_headers
            )

            if (
                has_debtors
                and has_total_credit
            ):
                return row_index

        raise SBSParseError(
            "No se encontró una fila "
            "de encabezados compatible "
            "con una tabla de medidas SBS."
        )

    @classmethod
    def _find_title(
        cls,
        *,
        sheet,
        header_row: int,
    ) -> str:
        """
        B-2311 publica el título en más
        de una fila.

        Se concatenan únicamente los textos
        anteriores a la fecha Excel.
        """

        parts: list[str] = []

        for row_index in range(
            header_row
        ):
            value = (
                sheet.cell_value(
                    row_index,
                    0,
                )
            )

            if cls._is_number(
                value
            ):
                if parts:
                    break

                continue

            if not isinstance(
                value,
                str,
            ):
                continue

            cleaned = (
                cls._clean_text(
                    value
                )
            )

            if not cleaned:
                continue

            if (
                cleaned.startswith("(")
                and
                cleaned.endswith(")")
            ):
                continue

            parts.append(
                cleaned
            )

        if not parts:
            raise SBSParseError(
                "No se encontró el título "
                "de la tabla SBS."
            )

        return " ".join(
            parts
        )

    @classmethod
    def _find_report_date(
        cls,
        *,
        workbook,
        sheet,
        header_row: int,
    ) -> date:
        for row_index in range(
            header_row
        ):
            value = (
                sheet.cell_value(
                    row_index,
                    0,
                )
            )

            if not cls._is_number(
                value
            ):
                continue

            numeric_value = float(
                value
            )

            if not (
                1
                <= numeric_value
                <= 100000
            ):
                continue

            try:
                converted = (
                    xlrd
                    .xldate_as_datetime(
                        numeric_value,
                        workbook.datemode,
                    )
                )

            except (
                ValueError,
                OverflowError,
            ):
                continue

            if not (
                1900
                <= converted.year
                <= 2100
            ):
                continue

            return converted.date()

        raise SBSParseError(
            "No se encontró una fecha "
            "válida dentro de la tabla SBS."
        )

    @classmethod
    def _find_report_unit(
        cls,
        *,
        sheet,
        header_row: int,
    ) -> str:
        for row_index in range(
            header_row
        ):
            value = (
                sheet.cell_value(
                    row_index,
                    0,
                )
            )

            if not isinstance(
                value,
                str,
            ):
                continue

            cleaned = (
                cls._clean_text(
                    value
                )
            )

            normalized = (
                cls._normalize_text(
                    cleaned
                )
            )

            if (
                "en miles de soles"
                in normalized
            ):
                return cleaned

        raise SBSParseError(
            "No se encontró la unidad "
            "monetaria del reporte SBS."
        )

    @classmethod
    def _extract_measures(
        cls,
        *,
        sheet,
        header_row: int,
        report_unit: str,
    ) -> list[SBSMeasure]:
        measures: list[
            SBSMeasure
        ] = []

        for column_index in range(
            1,
            sheet.ncols,
        ):
            header = (
                cls._clean_text(
                    sheet.cell_value(
                        header_row,
                        column_index,
                    )
                )
            )

            if not header:
                continue

            unit = (
                cls._resolve_measure_unit(
                    measure_name=header,
                    report_unit=report_unit,
                )
            )

            measures.append(
                SBSMeasure(
                    column_index=(
                        column_index
                    ),
                    name=header,
                    unit=unit,
                )
            )

        return measures

    @classmethod
    def _resolve_measure_unit(
        cls,
        *,
        measure_name: str,
        report_unit: str,
    ) -> str | None:
        normalized = (
            cls._normalize_text(
                measure_name
            )
        )

        if (
            "%"
            in measure_name
            or
            "distribucion"
            in normalized
        ):
            return "%"

        if (
            "credito"
            in normalized
        ):
            return report_unit

        # "Número de Deudores" no trae
        # una unidad explícita separada.
        #
        # No se inventa "personas",
        # "clientes", etc.
        return None

    @classmethod
    def _find_data_rows(
        cls,
        *,
        sheet,
        header_row: int,
        measures: list[SBSMeasure],
    ) -> list[int]:
        result: list[int] = []

        seen_data = False

        for row_index in range(
            header_row + 1,
            sheet.nrows,
        ):
            label = (
                cls._clean_text(
                    sheet.cell_value(
                        row_index,
                        0,
                    )
                )
            )

            numeric_count = sum(
                1
                for measure
                in measures
                if cls._is_number(
                    sheet.cell_value(
                        row_index,
                        measure.column_index,
                    )
                )
            )

            if (
                label
                and numeric_count > 0
            ):
                result.append(
                    row_index
                )

                seen_data = True
                continue

            if (
                seen_data
                and label
                and numeric_count == 0
            ):
                # Comenzó el bloque textual
                # posterior a los datos.
                break

        return result

    @classmethod
    def _extract_observations(
        cls,
        *,
        sheet,
        data_rows: list[int],
        measures: list[SBSMeasure],
    ) -> list[
        SBSMeasureObservation
    ]:
        observations: list[
            SBSMeasureObservation
        ] = []

        current_credit_type: (
            str | None
        ) = None

        current_sector: (
            str | None
        ) = None

        for row_index in data_rows:
            raw_label = (
                sheet.cell_value(
                    row_index,
                    0,
                )
            )

            label = (
                cls._clean_text(
                    raw_label
                )
            )

            if not label:
                raise SBSParseError(
                    "Se encontró una fila "
                    "estadística SBS sin "
                    "categoría."
                )

            source_indent = (
                cls._leading_whitespace(
                    raw_label
                )
            )

            normalized_label = (
                cls._normalize_text(
                    label
                )
            )

            is_total = (
                normalized_label
                .startswith(
                    "total "
                )
            )

            if source_indent == 0:
                current_sector = None

                if is_total:
                    category_level = (
                        "total"
                    )

                    credit_type = None
                    sector = None
                    subsector = None

                else:
                    category_level = (
                        "credit_type"
                    )

                    current_credit_type = (
                        label
                    )

                    credit_type = label
                    sector = None
                    subsector = None

            elif source_indent >= 9:
                if (
                    current_credit_type
                    is None
                    or current_sector
                    is None
                ):
                    raise SBSParseError(
                        "Se encontró un "
                        "subsector SBS sin "
                        "sector padre."
                    )

                category_level = (
                    "subsector"
                )

                credit_type = (
                    current_credit_type
                )

                sector = (
                    current_sector
                )

                subsector = label

            else:
                if (
                    current_credit_type
                    is None
                ):
                    raise SBSParseError(
                        "Se encontró un "
                        "sector SBS sin "
                        "tipo de crédito padre."
                    )

                category_level = (
                    "sector"
                )

                current_sector = label

                credit_type = (
                    current_credit_type
                )

                sector = label
                subsector = None

            for measure in measures:
                raw_value = (
                    sheet.cell_value(
                        row_index,
                        measure.column_index,
                    )
                )

                value = (
                    cls._to_decimal(
                        raw_value
                    )
                )

                observations.append(
                    SBSMeasureObservation(
                        category=label,
                        category_level=(
                            category_level
                        ),
                        source_indent=(
                            source_indent
                        ),
                        credit_type=(
                            credit_type
                        ),
                        sector=sector,
                        subsector=subsector,
                        measure=(
                            measure.name
                        ),
                        value=value,
                        unit=measure.unit,
                        is_total=is_total,
                    )
                )

        return observations

    @classmethod
    def _extract_notes(
        cls,
        *,
        sheet,
        data_rows: list[int],
    ) -> list[str]:
        if not data_rows:
            return []

        start_row = (
            max(data_rows) + 1
        )

        notes: list[str] = []

        for row_index in range(
            start_row,
            sheet.nrows,
        ):
            value = (
                sheet.cell_value(
                    row_index,
                    0,
                )
            )

            if not isinstance(
                value,
                str,
            ):
                continue

            cleaned = (
                cls._clean_text(
                    value
                )
            )

            if not cleaned:
                continue

            notes.append(
                cleaned
            )

        return notes

    @classmethod
    def _extract_report_code(
        cls,
        filename: str,
    ) -> str | None:
        match = (
            cls.REPORT_CODE_PATTERN
            .search(
                filename
            )
        )

        if not match:
            return None

        return (
            match.group(1)
            .upper()
        )

    @staticmethod
    def _leading_whitespace(
        value,
    ) -> int:
        if not isinstance(
            value,
            str,
        ):
            return 0

        return (
            len(value)
            - len(
                value.lstrip()
            )
        )

    @staticmethod
    def _clean_text(
        value,
    ) -> str:
        if value is None:
            return ""

        return " ".join(
            str(value)
            .strip()
            .split()
        )

    @staticmethod
    def _normalize_text(
        value: str,
    ) -> str:
        normalized = (
            unicodedata.normalize(
                "NFKD",
                value,
            )
        )

        without_accents = "".join(
            character
            for character
            in normalized
            if not unicodedata
            .combining(
                character
            )
        )

        return " ".join(
            without_accents
            .casefold()
            .split()
        )

    @staticmethod
    def _is_number(
        value,
    ) -> bool:
        return (
            isinstance(
                value,
                (int, float),
            )
            and
            not isinstance(
                value,
                bool,
            )
        )

    @staticmethod
    def _is_blank(
        value,
    ) -> bool:
        if value is None:
            return True

        if isinstance(
            value,
            str,
        ):
            return not (
                value.strip()
            )

        return False

    @classmethod
    def _to_decimal(
        cls,
        value,
    ) -> Decimal | None:
        if cls._is_blank(
            value
        ):
            return None

        if cls._is_number(
            value
        ):
            try:
                return Decimal(
                    str(value)
                )

            except (
                InvalidOperation,
                ValueError,
            ) as exc:
                raise SBSParseError(
                    "No fue posible "
                    "convertir un valor "
                    "numérico SBS."
                ) from exc

        if isinstance(
            value,
            str,
        ):
            cleaned = (
                value.strip()
            )

            try:
                return Decimal(
                    cleaned
                )

            except InvalidOperation as exc:
                raise SBSParseError(
                    "Se encontró un valor "
                    "SBS no numérico dentro "
                    "de una tabla de medidas: "
                    f"{value!r}"
                ) from exc

        raise SBSParseError(
            "Se encontró un tipo de "
            "valor SBS no soportado "
            "dentro de una tabla "
            "de medidas."
        )