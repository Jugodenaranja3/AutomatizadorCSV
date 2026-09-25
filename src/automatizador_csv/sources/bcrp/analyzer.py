import re
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from .exceptions import (
    BCRPParseError,
    BCRPRequestError,
    InvalidBCRPUrlError,
)
from .models import BCRPDataset, BCRPSeries


class BCRPAnalyzer:
    """
    Analiza páginas generales de BCRPData y descubre las series
    estadísticas disponibles en ellas.

    Este componente NO descarga todavía los valores estadísticos.
    Su única responsabilidad en el BATCH 1 es descubrir metadatos.
    """

    HOST = "estadisticas.bcrp.gob.pe"

    FREQUENCY_MAP = {
        "diarias": "diaria",
        "semanales": "semanal",
        "mensuales": "mensual",
        "trimestrales": "trimestral",
        "anuales": "anual",
    }

    MONTH_PATTERN = (
        r"(?:Ene|Feb|Mar|Abr|May|Jun|Jul|Ago|Sep|Oct|Nov|Dic)"
    )

    PERIOD_PATTERN = rf"{MONTH_PATTERN}-\d{{4}}"

    SERIES_CODE_PATTERN = re.compile(
        r"\b[A-Z]{2,4}\d{4,8}[A-Z]{1,4}\b"
    )

    ROW_PATTERN = re.compile(
        rf"(?P<code>[A-Z]{{2,4}}\d{{4,8}}[A-Z]{{1,4}})"
        rf"\s+"
        rf"(?P<name>.+?)"
        rf"\s+"
        rf"(?P<start>{PERIOD_PATTERN})"
        rf"\s+"
        rf"(?P<end>{PERIOD_PATTERN})"
        rf"\s+"
        rf"(?P<updated>\d{{2}}-\d{{2}}-\d{{4}})"
        rf"\s*$",
        re.IGNORECASE,
    )

    def __init__(self, timeout_seconds: float = 30.0) -> None:
        self.timeout_seconds = timeout_seconds

    async def analyze(self, url: str) -> BCRPDataset:
        """
        Descarga y analiza una página general de series BCRP.
        """

        self.validate_url(url)

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                follow_redirects=True,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 "
                        "(compatible; AutomatizadorCSV/0.1; "
                        "+BCRPData research client)"
                    )
                },
            ) as client:
                response = await client.get(url)
                response.raise_for_status()

        except httpx.HTTPError as exc:
            raise BCRPRequestError(
                f"No fue posible consultar BCRPData: {exc}"
            ) from exc

        return self.parse_html(
            url=str(response.url),
            html=response.text,
        )

    @classmethod
    def validate_url(cls, url: str) -> None:
        """
        Comprueba que la URL sea realmente de BCRPData.
        """

        parsed = urlparse(url)

        if parsed.scheme not in {"http", "https"}:
            raise InvalidBCRPUrlError(
                "La URL debe comenzar con http:// o https://"
            )

        if parsed.hostname != cls.HOST:
            raise InvalidBCRPUrlError(
                f"La URL no pertenece a {cls.HOST}"
            )

        if "/estadisticas/series/" not in parsed.path:
            raise InvalidBCRPUrlError(
                "La URL no corresponde al módulo de series de BCRPData."
            )

    @classmethod
    def parse_html(
        cls,
        url: str,
        html: str,
    ) -> BCRPDataset:
        """
        Interpreta el HTML ya descargado.

        Está separado de analyze() para poder probar el parser
        sin necesidad de Internet.
        """

        cls.validate_url(url)

        soup = BeautifulSoup(html, "lxml")

        frequency = cls._extract_frequency(url)
        dataset_name = cls._extract_dataset_name(soup)
        series = cls._extract_series(
            soup=soup,
            page_url=url,
            frequency=frequency,
        )

        if not series:
            raise BCRPParseError(
                "No se encontraron series estadísticas en la página."
            )

        return BCRPDataset(
            frequency=frequency,
            dataset_name=dataset_name,
            series_count=len(series),
            source_url=url,
            series=series,
        )

    @classmethod
    def _extract_frequency(cls, url: str) -> str:
        parsed = urlparse(url)
        path_parts = [
            part.lower()
            for part in parsed.path.split("/")
            if part
        ]

        for url_value, normalized_value in cls.FREQUENCY_MAP.items():
            if url_value in path_parts:
                return normalized_value

        raise BCRPParseError(
            "No fue posible identificar la frecuencia de la página BCRP."
        )

    @classmethod
    def _extract_dataset_name(cls, soup: BeautifulSoup) -> str:
        """
        Identifica el nombre específico del dataset.

        BCRP suele mostrar:
        H1 -> Series Mensuales (12 series)
        H2 -> Nombre real del dataset - (12 series)

        Se prioriza el encabezado específico que utiliza la forma:
        "<nombre> - (<n> series)".
        """

        # Primera opción:
        # buscar específicamente el encabezado que tiene
        # " - (N series)", que corresponde al dataset concreto.
        for element in soup.find_all(["h1", "h2", "h3"]):
            text = " ".join(element.stripped_strings).strip()

            if not text:
                continue

            match = re.match(
                r"^(?P<name>.+?)\s*-\s*"
                r"\(\s*\d+\s+series?\s*\)\s*$",
                text,
                flags=re.IGNORECASE,
            )

            if match:
                name = match.group("name").strip()

                if name:
                    return name

        # Segunda opción:
        # intentar obtener el último elemento textual del breadcrumb.
        breadcrumbs = soup.select(
            ".breadcrumb li, "
            ".breadcrumb-item, "
            "ul.breadcrumb li"
        )

        if breadcrumbs:
            text = " ".join(
                breadcrumbs[-1].stripped_strings
            ).strip()

            if text:
                return text

        # Último fallback:
        # un encabezado que no sea el genérico "Series Mensuales",
        # "Series Anuales", etc.
        for element in soup.find_all(["h1", "h2", "h3"]):
            text = " ".join(element.stripped_strings).strip()

            if not text:
                continue

            if re.match(
                r"^Series\s+"
                r"(Diarias|Semanales|Mensuales|Trimestrales|Anuales)"
                r"\b",
                text,
                flags=re.IGNORECASE,
            ):
                continue

            cleaned = re.sub(
                r"\s*-\s*\(\s*\d+\s+series?\s*\)\s*$",
                "",
                text,
                flags=re.IGNORECASE,
            ).strip()

            if cleaned:
                return cleaned

        raise BCRPParseError(
            "No fue posible identificar el nombre del dataset."
        )

    @classmethod
    def _extract_series(
        cls,
        soup: BeautifulSoup,
        page_url: str,
        frequency: str,
    ) -> list[BCRPSeries]:
        """
        Busca filas que contengan:

        Código
        Nombre
        Fecha inicio
        Fecha fin
        Última actualización

        No depende de posiciones rígidas de columnas; primero interpreta
        el contenido completo de cada fila.
        """

        found: dict[str, BCRPSeries] = {}

        for row in soup.find_all("tr"):
            row_text = " ".join(row.stripped_strings).strip()

            if not row_text:
                continue

            match = cls.ROW_PATTERN.search(row_text)

            if not match:
                continue

            code = match.group("code").upper()
            name = match.group("name").strip()
            start_period = match.group("start")
            end_period = match.group("end")
            last_update = match.group("updated")

            result_url = cls._find_result_url(
                row=row,
                page_url=page_url,
                code=code,
                frequency=frequency,
            )

            found[code] = BCRPSeries(
                code=code,
                name=name,
                start_period=start_period,
                end_period=end_period,
                last_update=last_update,
                result_url=result_url,
            )

        return list(found.values())

    @classmethod
    def _find_result_url(
        cls,
        row,
        page_url: str,
        code: str,
        frequency: str,
    ) -> str:
        """
        Prefiere utilizar el enlace real presente en el HTML.

        Si por alguna razón no estuviera en la fila, construye la
        dirección individual conocida de BCRPData.
        """

        for anchor in row.find_all("a", href=True):
            href = anchor.get("href", "")

            if code.lower() in href.lower():
                return urljoin(page_url, href)

        frequency_url = {
            "diaria": "diarias",
            "semanal": "semanales",
            "mensual": "mensuales",
            "trimestral": "trimestrales",
            "anual": "anuales",
        }[frequency]

        return (
            "https://estadisticas.bcrp.gob.pe/"
            f"estadisticas/series/{frequency_url}/"
            f"resultados/{code}/html"
        )
