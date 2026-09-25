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

    Por ahora solamente implementamos frecuencia mensual,
    que es la frecuencia que ya hemos validado con datos reales.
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
                f"Periodo mensual BCRP no reconocido: {period}"
            )

        month_key = match.group("month").casefold()
        year = int(match.group("year"))

        month = cls.MONTHS.get(month_key)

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
    def to_api_period(
        cls,
        period: str,
    ) -> str:
        """
        Convierte:

        Ene-1991 -> 1991-1
        Ago-2026 -> 2026-8

        que es el formato esperado por la API BCRP.
        """

        normalized = cls.normalize_monthly(period)

        return (
            f"{normalized.year}-"
            f"{normalized.month}"
        )
