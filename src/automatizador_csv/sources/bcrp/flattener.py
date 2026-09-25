from __future__ import annotations

from decimal import Decimal, InvalidOperation

from .exceptions import BCRPParseError
from .models import (
    BCRPApiResult,
    BCRPFlattenedDataset,
    BCRPFlattenedRow,
)
from .time_normalizer import BCRPTimeNormalizer


class BCRPFlattener:
    """
    Convierte datasets BCRP en formato ancho (wide)
    hacia una estructura larga (long).

    Primera versión:
    - frecuencia mensual;
    - encabezados con patrón:
      TITULO COMUN - CATEGORIA;
    - conservación de trazabilidad;
    - valores numéricos exactos mediante Decimal.
    """

    MISSING_VALUES = {
        "",
        "n.d.",
        "n.d",
        "nd",
        "-",
    }

    @classmethod
    def flatten_monthly(
        cls,
        api_result: BCRPApiResult,
    ) -> BCRPFlattenedDataset:
        if not api_result.series:
            raise BCRPParseError(
                "No existen series para aplanar."
            )

        title, categories = cls._extract_structure(
            api_result
        )

        rows: list[BCRPFlattenedRow] = []

        series_by_code = {
            series.code: series
            for series in api_result.series
        }

        ordered_periods = sorted(
            api_result.periods,
            key=lambda period: (
                BCRPTimeNormalizer
                .normalize_monthly(period.period)
                .date
            ),
        )

        for period in ordered_periods:
            normalized_period = (
                BCRPTimeNormalizer.normalize_monthly(
                    period.period
                )
            )

            for code in api_result.requested_codes:
                if code not in series_by_code:
                    raise BCRPParseError(
                        f"No existen metadatos para {code}."
                    )

                if code not in categories:
                    raise BCRPParseError(
                        f"No existe categoría para {code}."
                    )

                series = series_by_code[code]

                raw_value = period.values.get(code)

                numeric_value = cls._parse_value(
                    raw_value
                )

                rows.append(
                    BCRPFlattenedRow(
                        category=categories[code],
                        date=normalized_period.date,
                        year=normalized_period.year,
                        month=normalized_period.month,
                        value=numeric_value,
                        series_code=code,
                        series_name=series.name,
                        original_period=period.period,
                        raw_value=raw_value,
                    )
                )

        return BCRPFlattenedDataset(
            title=title,
            frequency="mensual",
            row_count=len(rows),
            rows=rows,
        )

    @classmethod
    def _extract_structure(
        cls,
        api_result: BCRPApiResult,
    ) -> tuple[str, dict[str, str]]:
        """
        Detecta:

        TITULO COMUN - CATEGORIA A
        TITULO COMUN - CATEGORIA B

        y produce:

        titulo:
            TITULO COMUN

        categorias:
            codigo1 -> CATEGORIA A
            codigo2 -> CATEGORIA B
        """

        split_names: dict[
            str,
            tuple[str, str],
        ] = {}

        for series in api_result.series:
            parts = series.name.split(
                " - ",
                maxsplit=1,
            )

            if len(parts) != 2:
                raise BCRPParseError(
                    "La serie no contiene el patrón "
                    "'Título - Categoría': "
                    f"{series.name}"
                )

            title = parts[0].strip()
            category = parts[1].strip()

            if not title or not category:
                raise BCRPParseError(
                    "No fue posible separar título y "
                    f"categoría en: {series.name}"
                )

            split_names[series.code] = (
                title,
                category,
            )

        normalized_titles = {
            cls._normalize_text(title)
            for title, _ in split_names.values()
        }

        if len(normalized_titles) != 1:
            raise BCRPParseError(
                "Las series no comparten un único título "
                "común. El aplanado automático se detiene "
                "para evitar una interpretación incorrecta."
            )

        first_code = api_result.requested_codes[0]

        if first_code not in split_names:
            raise BCRPParseError(
                "No se encontró la primera serie solicitada."
            )

        title = split_names[first_code][0]

        categories = {
            code: category
            for code, (_, category)
            in split_names.items()
        }

        return title, categories

    @staticmethod
    def _normalize_text(value: str) -> str:
        return " ".join(
            value.split()
        ).casefold()

    @classmethod
    def _parse_value(
        cls,
        raw_value: str | None,
    ) -> Decimal | None:
        if raw_value is None:
            return None

        cleaned = raw_value.strip()

        if cleaned.casefold() in cls.MISSING_VALUES:
            return None

        try:
            return Decimal(cleaned)

        except InvalidOperation as exc:
            raise BCRPParseError(
                "Se encontró un valor estadístico "
                f"no reconocido: {raw_value!r}"
            ) from exc
