from __future__ import annotations

import csv
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from bs4 import BeautifulSoup

from .exceptions import BCRPParseError
from .time_normalizer import BCRPTimeNormalizer


class BCRPDailyResultsParser:
    """
    Interpreta la página oficial de resultados diarios
    de BCRPData.

    Se utiliza únicamente como fallback cuando la
    respuesta JSON contiene un valor diario malformado.
    """

    RESULTS_BASE_URL = (
        "https://estadisticas.bcrp.gob.pe/"
        "estadisticas/series/diarias/resultados"
    )

    MISSING_VALUES = {
        "",
        "n.d.",
        "n.d",
        "nd",
        "-",
        "n/a",
        "na",
        "null",
        "none",
    }

    @classmethod
    def build_url(
        cls,
        *,
        series_code: str,
        target_date: date,
    ) -> str:
        code = series_code.strip().upper()

        if not code:
            raise BCRPParseError(
                "El código de serie BCRP no puede estar vacío."
            )

        date_text = target_date.isoformat()

        return (
            f"{cls.RESULTS_BASE_URL}/{code}/html/"
            f"{date_text}/{date_text}/"
        )

    @staticmethod
    def _normalize_daily_period(
        period_text: str,
    ):
        """
        Normaliza los formatos de período que utiliza
        la página oficial de resultados diarios de BCRP.

        El HTML oficial puede devolver fechas compactas
        como:

            14Set17

        mientras que la respuesta JSON utiliza:

            14.Set.17

        Se transforma el formato compacto al formato que
        ya entiende BCRPTimeNormalizer.
        """

        cleaned = period_text.strip()

        compact = cleaned.replace(".", "")

        match = re.fullmatch(
            r"(\d{1,2})"
            r"(Ene|Feb|Mar|Abr|May|Jun|Jul|Ago|Set|Oct|Nov|Dic)"
            r"(\d{2})",
            compact,
            flags=re.IGNORECASE,
        )

        if match:
            day, month, year = match.groups()

            month = (
                month[:1].upper()
                + month[1:].lower()
            )

            canonical_period = (
                f"{int(day):02d}."
                f"{month}."
                f"{year}"
            )

            return (
                BCRPTimeNormalizer
                .normalize_daily(
                    canonical_period
                )
            )

        return (
            BCRPTimeNormalizer
            .normalize_daily(
                cleaned
            )
        )

    @classmethod
    def parse_value(
        cls,
        html: str,
        *,
        target_date: date,
    ) -> str | None:
        """
        Busca el valor correspondiente exactamente a target_date.

        Devuelve:
        - str: valor estadístico válido;
        - None: el BCRP publica explícitamente un valor faltante.

        Si la fecha no existe o el valor recuperado tampoco es
        interpretable como valor estadístico, lanza BCRPParseError.
        """

        if not isinstance(html, str) or not html.strip():
            raise BCRPParseError(
                "La página de resultados diarios de BCRP está vacía."
            )

        soup = BeautifulSoup(
            html,
            "html.parser",
        )

        # Caso 1: HTML con tabla real.
        table_rows = []

        for row in soup.find_all("tr"):
            cells = [
                cell.get_text(
                    " ",
                    strip=True,
                )
                for cell in row.find_all(
                    ["th", "td"]
                )
            ]

            if cells:
                table_rows.append(cells)

        # Caso 2: BCRP puede entregar las filas mediante <br>.
        if table_rows:
            rows = table_rows

        else:
            text = soup.get_text("\n")

            rows = []

            for line in text.splitlines():
                line = line.strip()

                if not line:
                    continue

                try:
                    parsed = next(
                        csv.reader([line])
                    )
                except csv.Error:
                    continue

                if parsed:
                    rows.append(
                        [
                            cell.strip()
                            for cell in parsed
                        ]
                    )

        for row in rows:
            if len(row) < 2:
                continue

            period_text = (
                row[0]
                .strip()
                .strip('"')
            )

            try:
                normalized = (
                    cls._normalize_daily_period(
                        period_text
                    )
                )

            except BCRPParseError:
                # Puede ser la cabecera.
                continue

            if normalized.date != target_date:
                continue

            value = (
                row[1]
                .strip()
                .strip('"')
            )

            if (
                value.casefold()
                in cls.MISSING_VALUES
            ):
                return None

            if not cls._is_numeric(value):
                raise BCRPParseError(
                    "La página oficial de resultados "
                    "diarios de BCRP devolvió un "
                    "valor no numérico para "
                    f"{period_text}: {value!r}"
                )

            return value

        raise BCRPParseError(
            "No se encontró en la página de resultados "
            "diarios de BCRP el período esperado: "
            f"{target_date.isoformat()}."
        )

    @staticmethod
    def _is_numeric(
        value: str,
    ) -> bool:
        cleaned = value.strip()

        # Mantiene compatibilidad con valores como 3,75.
        if (
            "," in cleaned
            and "." not in cleaned
        ):
            cleaned = cleaned.replace(
                ",",
                ".",
            )

        try:
            Decimal(cleaned)

        except InvalidOperation:
            return False

        return True