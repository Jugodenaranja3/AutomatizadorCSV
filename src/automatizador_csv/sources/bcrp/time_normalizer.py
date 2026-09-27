import calendar
import re
from dataclasses import dataclass
from datetime import date

from .exceptions import BCRPParseError


@dataclass(frozen=True)
class NormalizedPeriod:
    original: str
    date: date
    year: int
    month: int


class BCRPTimeNormalizer:
    """
    Normaliza períodos temporales de BCRP.

    Frecuencias nativas soportadas:

    - diaria;
    - mensual;
    - trimestral;
    - anual.

    El valor original siempre se conserva
    para mantener trazabilidad.
    """

    MONTHS = {
        "ene": 1,
        "feb": 2,
        "mar": 3,
        "abr": 4,
        "may": 5,
        "jun": 6,
        "jul": 7,
        "ago": 8,
        "sep": 9,
        "set": 9,
        "oct": 10,
        "nov": 11,
        "dic": 12,
    }

    SUPPORTED_FREQUENCIES = {
        "diaria",
        "mensual",
        "trimestral",
        "anual",
    }

    @staticmethod
    def _expand_year(
        year_text: str,
    ) -> int:
        """
        Convierte años de dos dígitos usados
        por algunas respuestas de BCRP:

        24 -> 2024
        97 -> 1997

        Para cuatro dígitos conserva
        directamente el año.
        """

        if len(year_text) == 4:
            return int(year_text)

        year = int(year_text)

        if year <= 68:
            return 2000 + year

        return 1900 + year

    @classmethod
    def normalize_daily(
        cls,
        period: str,
    ) -> NormalizedPeriod:
        """
        Soporta tanto el formato publicado
        en las páginas BCRP:

        02-01-1997

        como el formato que puede devolver
        la API:

        20.Jul.26
        """

        value = period.strip()

        api_match = re.fullmatch(
            r"(?P<year>\d{4})-"
            r"(?P<month>\d{1,2})-"
            r"(?P<day>\d{1,2})",
            value,
        )

        if api_match:
            year = int(
                api_match.group("year")
            )

            month = int(
                api_match.group("month")
            )

            day = int(
                api_match.group("day")
            )

            try:
                normalized_date = date(
                    year,
                    month,
                    day,
                )

            except ValueError as exc:
                raise BCRPParseError(
                    "Periodo diario BCRP "
                    f"no reconocido: {period}"
                ) from exc

            return NormalizedPeriod(
                original=period,
                date=normalized_date,
                year=year,
                month=month,
            )

        numeric_match = re.fullmatch(
            r"(?P<day>\d{1,2})-"
            r"(?P<month>\d{1,2})-"
            r"(?P<year>\d{4})",
            value,
        )

        if numeric_match:
            day = int(
                numeric_match.group("day")
            )

            month = int(
                numeric_match.group("month")
            )

            year = int(
                numeric_match.group("year")
            )

            try:
                normalized_date = date(
                    year,
                    month,
                    day,
                )

            except ValueError as exc:
                raise BCRPParseError(
                    "Periodo diario BCRP "
                    f"no reconocido: {period}"
                ) from exc

            return NormalizedPeriod(
                original=period,
                date=normalized_date,
                year=year,
                month=month,
            )

        textual_match = re.fullmatch(
            r"(?P<day>\d{1,2})"
            r"[.\- ]"
            r"(?P<month>[A-Za-zÁÉÍÓÚáéíóú]{3})"
            r"[.\- ]"
            r"(?P<year>\d{2}|\d{4})",
            value,
        )

        if not textual_match:
            raise BCRPParseError(
                "Periodo diario BCRP "
                f"no reconocido: {period}"
            )

        day = int(
            textual_match.group("day")
        )

        month_key = (
            textual_match
            .group("month")
            .casefold()
        )

        month = cls.MONTHS.get(
            month_key
        )

        if month is None:
            raise BCRPParseError(
                "Mes diario BCRP "
                f"no reconocido: {period}"
            )

        year = cls._expand_year(
            textual_match.group("year")
        )

        try:
            normalized_date = date(
                year,
                month,
                day,
            )

        except ValueError as exc:
            raise BCRPParseError(
                "Periodo diario BCRP "
                f"no reconocido: {period}"
            ) from exc

        return NormalizedPeriod(
            original=period,
            date=normalized_date,
            year=year,
            month=month,
        )

    @classmethod
    def normalize_monthly(
        cls,
        period: str,
    ) -> NormalizedPeriod:
        """
        Ejemplos soportados:

        Ene.2024
        Ene-2024
        Sep.2026
        """

        value = period.strip()

        match = re.fullmatch(
            r"(?P<month>[A-Za-zÁÉÍÓÚáéíóú]{3})"
            r"[.\- ]"
            r"(?P<year>\d{4})",
            value,
        )

        if not match:
            raise BCRPParseError(
                "Periodo mensual BCRP "
                f"no reconocido: {period}"
            )

        month_key = (
            match.group("month")
            .casefold()
        )

        year = int(
            match.group("year")
        )

        month = cls.MONTHS.get(
            month_key
        )

        if month is None:
            raise BCRPParseError(
                f"Mes BCRP no reconocido: {period}"
            )

        last_day = calendar.monthrange(
            year,
            month,
        )[1]

        normalized_date = date(
            year,
            month,
            last_day,
        )

        return NormalizedPeriod(
            original=period,
            date=normalized_date,
            year=year,
            month=month,
        )

    @classmethod
    def normalize_quarterly(
        cls,
        period: str,
    ) -> NormalizedPeriod:
        """
        Soporta los formatos trimestrales
        observados en BCRP:

        Página:
            T1-1981

        Respuesta API:
            T1.24

        Periodo de consulta API:
            2024-1

        La fecha normalizada corresponde
        al último día del trimestre.
        """

        value = period.strip()

        display_match = re.fullmatch(
            r"T(?P<quarter>[1-4])"
            r"[.\- ]"
            r"(?P<year>\d{2}|\d{4})",
            value,
            flags=re.IGNORECASE,
        )

        api_match = re.fullmatch(
            r"(?P<year>\d{4})-"
            r"(?P<quarter>[1-4])",
            value,
        )

        if display_match:
            quarter = int(
                display_match.group(
                    "quarter"
                )
            )

            year = cls._expand_year(
                display_match.group(
                    "year"
                )
            )

        elif api_match:
            quarter = int(
                api_match.group(
                    "quarter"
                )
            )

            year = int(
                api_match.group(
                    "year"
                )
            )

        else:
            raise BCRPParseError(
                "Periodo trimestral BCRP "
                f"no reconocido: {period}"
            )

        month = quarter * 3

        last_day = calendar.monthrange(
            year,
            month,
        )[1]

        normalized_date = date(
            year,
            month,
            last_day,
        )

        return NormalizedPeriod(
            original=period,
            date=normalized_date,
            year=year,
            month=month,
        )

    @classmethod
    def normalize_annual(
        cls,
        period: str,
    ) -> NormalizedPeriod:
        """
        Convierte un periodo anual:

        2024
            ↓
        2024-12-31

        El 31 de diciembre es una convención
        de normalización.

        No implica que BCRP haya publicado
        la observación específicamente ese día.
        """

        value = period.strip()

        if not re.fullmatch(
            r"\d{4}",
            value,
        ):
            raise BCRPParseError(
                "Periodo anual BCRP "
                f"no reconocido: {period}. "
                "El formato esperado es YYYY."
            )

        year = int(value)

        if year < 1:
            raise BCRPParseError(
                f"Año BCRP no reconocido: {period}"
            )

        return NormalizedPeriod(
            original=period,
            date=date(
                year,
                12,
                31,
            ),
            year=year,
            month=12,
        )

    @classmethod
    def normalize(
        cls,
        period: str,
        *,
        frequency: str,
    ) -> NormalizedPeriod:
        """
        Normaliza un periodo según
        la frecuencia real del dataset.
        """

        normalized_frequency = (
            frequency
            .strip()
            .casefold()
        )

        if normalized_frequency == "diaria":
            return cls.normalize_daily(
                period
            )

        if normalized_frequency == "mensual":
            return cls.normalize_monthly(
                period
            )

        if (
            normalized_frequency
            == "trimestral"
        ):
            return cls.normalize_quarterly(
                period
            )

        if normalized_frequency == "anual":
            return cls.normalize_annual(
                period
            )

        raise BCRPParseError(
            "La normalización temporal "
            "no soporta la frecuencia: "
            f"{frequency}."
        )

    @classmethod
    def to_api_period(
        cls,
        period: str,
        *,
        frequency: str = "mensual",
    ) -> str:
        """
        Convierte el periodo publicado
        por BCRP al formato de consulta API.

        Diaria:
            02-01-1997
            ↓
            02-01-1997

        Mensual:
            Ene-1991
            ↓
            1991-1

        Trimestral:
            T1-2024
            ↓
            2024-1

        Anual:
            2024
            ↓
            2024
        """

        normalized_frequency = (
            frequency
            .strip()
            .casefold()
        )

        normalized = cls.normalize(
            period,
            frequency=normalized_frequency,
        )

        if normalized_frequency == "diaria":
            return (
                f"{normalized.year}-"
                f"{normalized.month}-"
                f"{normalized.date.day}"
            )

        if normalized_frequency == "mensual":
            return (
                f"{normalized.year}-"
                f"{normalized.month}"
            )

        if (
            normalized_frequency
            == "trimestral"
        ):
            quarter = (
                (normalized.month - 1)
                // 3
            ) + 1

            return (
                f"{normalized.year}-"
                f"{quarter}"
            )

        if normalized_frequency == "anual":
            return str(
                normalized.year
            )

        raise BCRPParseError(
            "La conversión a periodo API "
            "no soporta la frecuencia: "
            f"{frequency}."
        )