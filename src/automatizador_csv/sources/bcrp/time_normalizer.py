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

    Frecuencias validadas actualmente:
    - mensual;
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
        "mensual",
        "anual",
    }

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

        El periodo original se conserva en:

        original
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
        la frecuencia del dataset.
        """

        normalized_frequency = (
            frequency
            .strip()
            .casefold()
        )

        if (
            normalized_frequency
            == "mensual"
        ):
            return cls.normalize_monthly(
                period
            )

        if (
            normalized_frequency
            == "anual"
        ):
            return cls.normalize_annual(
                period
            )

        raise BCRPParseError(
            "La normalización temporal "
            "todavía no soporta "
            f"la frecuencia: {frequency}."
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
        en la página al formato API BCRP.

        Mensual:

        Ene-1991
            ↓
        1991-1

        Anual:

        2024
            ↓
        2024

        'mensual' continúa siendo el valor
        por defecto para mantener compatibilidad
        con el código ya existente.
        """

        normalized_frequency = (
            frequency
            .strip()
            .casefold()
        )

        normalized = cls.normalize(
            period,
            frequency=(
                normalized_frequency
            ),
        )

        if (
            normalized_frequency
            == "mensual"
        ):
            return (
                f"{normalized.year}-"
                f"{normalized.month}"
            )

        if (
            normalized_frequency
            == "anual"
        ):
            return str(
                normalized.year
            )

        raise BCRPParseError(
            "La conversión a periodo API "
            "todavía no soporta "
            f"la frecuencia: {frequency}."
        )