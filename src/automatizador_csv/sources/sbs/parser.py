from __future__ import annotations

from datetime import (
    date,
    datetime,
)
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
    SBSEntity,
    SBSObservation,
    SBSReport,
)


class SBSXlsParser:
    """
    Parser de reportes estadísticos oficiales
    SBS publicados en formato XLS.

    La primera implementación está validada
    contra el reporte C-1216:

        Créditos Directos Corporativos,
        a Grandes, Medianas, Pequeñas y
        Microempresas por Sector Económico
        y Caja Municipal.

    El parser evita depender de números de
    fila rígidos siempre que sea posible.

    Descubre:

    - título;
    - fecha;
    - unidad;
    - fila de encabezados;
    - entidades;
    - sectores;
    - fila total;
    - notas;
    - columnas estructurales vacías.
    """

    SOURCE = "SBS"

    SECTOR_HEADER_TOKEN = (
        "sector economico"
    )

    NOTE_PREFIXES = (
        "nota:",
        "http://",
        "https://",
    )

    REPORT_CODE_PATTERN = re.compile(
        r"([A-Za-z]{1,6}-\d{3,6})"
    )

    @classmethod
    def parse(
        cls,
        path: str | Path,
    ) -> SBSReport:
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
                "El parser SBS actual espera "
                "un archivo .xls."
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
                "El archivo SBS no contiene "
                "hojas."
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
    ) -> SBSReport:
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

        unit = (
            cls._find_unit(
                sheet=sheet,
                header_row=header_row,
            )
        )

        data_rows = (
            cls._find_data_rows(
                sheet=sheet,
                header_row=header_row,
            )
        )

        if not data_rows:
            raise SBSParseError(
                "No se encontraron filas "
                "estadísticas en el reporte SBS."
            )

        (
            entities,
            ignored_columns,
        ) = cls._extract_entities(
            sheet=sheet,
            header_row=header_row,
            data_rows=data_rows,
        )

        if not entities:
            raise SBSParseError(
                "No se encontraron entidades "
                "estadísticas en el reporte SBS."
            )

        observations = (
            cls._extract_observations(
                sheet=sheet,
                data_rows=data_rows,
                entities=entities,
            )
        )

        notes = (
            cls._extract_notes(
                sheet=sheet,
                header_row=header_row,
            )
        )

        report_code = (
            cls._extract_report_code(
                source_path.name
            )
        )

        return SBSReport(
            source=cls.SOURCE,
            report_code=report_code,
            title=title,
            report_date=report_date,
            unit=unit,
            sheet_name=sheet.name,
            entities=entities,
            observations=observations,
            notes=notes,
            ignored_columns=(
                ignored_columns
            ),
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
        Localiza la fila real de encabezados.

        No basta con encontrar las palabras
        'Sector Económico', porque el título
        del reporte también puede contenerlas.

        La fila de encabezados debe cumplir:

        - primera celda = 'Sector Económico';
        - existir al menos otra celda con
          contenido en la misma fila.
        """

        for row_index in range(
            sheet.nrows
        ):
            first_cell = (
                cls._clean_text(
                    sheet.cell_value(
                        row_index,
                        0,
                    )
                )
            )

            normalized = (
                cls._normalize_text(
                    first_cell
                )
            )

            if (
                normalized
                != cls.SECTOR_HEADER_TOKEN
            ):
                continue

            populated_cells = sum(
                1
                for column_index
                in range(
                    sheet.ncols
                )
                if cls._clean_text(
                    sheet.cell_value(
                        row_index,
                        column_index,
                    )
                )
            )

            if populated_cells >= 2:
                return row_index

        raise SBSParseError(
            "No se encontró la fila "
            "de encabezados SBS "
            "('Sector Económico')."
        )
    
    @classmethod
    def _find_title(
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

            if not cleaned:
                continue

            normalized = (
                cls._normalize_text(
                    cleaned
                )
            )

            if (
                normalized.startswith(
                    "("
                )
            ):
                continue

            return cleaned

        raise SBSParseError(
            "No se encontró el título "
            "del reporte SBS."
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

            # Los seriales Excel de los
            # reportes estadísticos modernos
            # SBS se encuentran dentro de
            # este rango amplio.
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
            "válida dentro del reporte SBS."
        )

    @classmethod
    def _find_unit(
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

            if (
                cleaned.startswith(
                    "("
                )
                and
                cleaned.endswith(
                    ")"
                )
            ):
                return cleaned

        raise SBSParseError(
            "No se encontró la unidad "
            "del reporte SBS."
        )

    @classmethod
    def _find_data_rows(
        cls,
        *,
        sheet,
        header_row: int,
    ) -> list[
        tuple[int, bool]
    ]:
        """
        Retorna:

            [
                (row_index, is_total_row),
                ...
            ]

        La fila total se identifica
        estructuralmente cuando aparece una
        nueva fila numérica después de un
        separador en blanco posterior al
        bloque principal de datos.

        En C-1216 esto identifica la fila 32
        sin depender del número 32.
        """

        result: list[
            tuple[int, bool]
        ] = []

        seen_data = False
        gap_after_data = False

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

            normalized_label = (
                cls._normalize_text(
                    label
                )
            )

            if (
                label
                and
                cls._is_note_text(
                    normalized_label
                )
            ):
                break

            numeric_count = sum(
                1
                for column_index
                in range(
                    1,
                    sheet.ncols,
                )
                if cls._is_number(
                    sheet.cell_value(
                        row_index,
                        column_index,
                    )
                )
            )

            if (
                label
                and
                numeric_count > 0
            ):
                is_total_row = (
                    seen_data
                    and
                    gap_after_data
                )

                result.append(
                    (
                        row_index,
                        is_total_row,
                    )
                )

                seen_data = True
                gap_after_data = False

                continue

            if (
                seen_data
                and
                not label
                and
                numeric_count == 0
            ):
                gap_after_data = True

        return result

    @classmethod
    def _extract_entities(
        cls,
        *,
        sheet,
        header_row: int,
        data_rows: list[
            tuple[int, bool]
        ],
    ) -> tuple[
        list[SBSEntity],
        list[int],
    ]:
        entities: list[
            SBSEntity
        ] = []

        ignored_columns: list[
            int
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
                cls._validate_unnamed_column(
                    sheet=sheet,
                    column_index=(
                        column_index
                    ),
                    data_rows=(
                        data_rows
                    ),
                )

                ignored_columns.append(
                    column_index
                )

                continue

            normalized = (
                cls._normalize_text(
                    header
                )
            )

            entities.append(
                SBSEntity(
                    column_index=(
                        column_index
                    ),
                    name=header,
                    is_total=(
                        normalized
                        .startswith(
                            "total "
                        )
                    ),
                )
            )

        return (
            entities,
            ignored_columns,
        )

    @classmethod
    def _validate_unnamed_column(
        cls,
        *,
        sheet,
        column_index: int,
        data_rows: list[
            tuple[int, bool]
        ],
    ) -> None:
        """
        SBS C-1216 contiene una columna
        estructural sin encabezado cuyo
        contenido es únicamente 0 o vacío.

        Esa columna puede ignorarse.

        Si en otro reporte una columna sin
        nombre contiene información distinta
        de cero, se detiene el procesamiento
        para no perder datos silenciosamente.
        """

        for (
            row_index,
            _,
        ) in data_rows:
            value = (
                sheet.cell_value(
                    row_index,
                    column_index,
                )
            )

            if cls._is_blank(
                value
            ):
                continue

            if (
                cls._is_number(
                    value
                )
                and
                Decimal(
                    str(value)
                )
                == Decimal("0")
            ):
                continue

            raise SBSParseError(
                "Se encontró información "
                "en una columna SBS sin "
                "encabezado. "
                f"Índice de columna: "
                f"{column_index}. "
                "El parser no la ignorará "
                "automáticamente."
            )

    @classmethod
    def _extract_observations(
        cls,
        *,
        sheet,
        data_rows: list[
            tuple[int, bool]
        ],
        entities: list[
            SBSEntity
        ],
    ) -> list[
        SBSObservation
    ]:
        observations: list[
            SBSObservation
        ] = []

        for (
            row_index,
            is_total_sector,
        ) in data_rows:
            sector = (
                cls._clean_text(
                    sheet.cell_value(
                        row_index,
                        0,
                    )
                )
            )

            if not sector:
                continue

            for entity in entities:
                raw_value = (
                    sheet.cell_value(
                        row_index,
                        entity.column_index,
                    )
                )

                value = (
                    cls._to_decimal(
                        raw_value
                    )
                )

                observations.append(
                    SBSObservation(
                        sector=sector,
                        entity=(
                            entity.name
                        ),
                        value=value,
                        is_total_sector=(
                            is_total_sector
                        ),
                        is_total_entity=(
                            entity.is_total
                        ),
                    )
                )

        return observations

    @classmethod
    def _extract_notes(
        cls,
        *,
        sheet,
        header_row: int,
    ) -> list[str]:
        notes: list[str] = []

        for row_index in range(
            header_row + 1,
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

            normalized = (
                cls._normalize_text(
                    cleaned
                )
            )

            if cls._is_note_text(
                normalized
            ):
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

    @classmethod
    def _is_note_text(
        cls,
        normalized_value: str,
    ) -> bool:
        return any(
            normalized_value
            .startswith(
                prefix
            )
            for prefix
            in cls.NOTE_PREFIXES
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
                    "No fue posible convertir "
                    "un valor numérico SBS."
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
                    "Se encontró un valor SBS "
                    "no numérico dentro de "
                    "la matriz estadística: "
                    f"{value!r}"
                ) from exc

        raise SBSParseError(
            "Se encontró un tipo de valor "
            "SBS no soportado dentro de "
            "la matriz estadística."
        )