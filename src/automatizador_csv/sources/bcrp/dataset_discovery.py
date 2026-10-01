from __future__ import annotations

import re
from urllib.parse import (
    urljoin,
    urlparse,
    urlunparse,
)

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel

from .exceptions import BCRPError
from .frequency_discovery import (
    BCRPFrequencyDiscovery,
)


class BCRPDatasetOption(BaseModel):
    name: str
    series_count: int
    url: str
    frequency: str


class BCRPDatasetDiscoveryResult(BaseModel):
    source: str = "BCRP"
    source_url: str
    category_name: str
    frequency: str
    category_series_count: int | None
    dataset_count: int
    datasets: list[BCRPDatasetOption]


class BCRPDatasetDiscovery:
    """
    Descubre los datasets/variantes contenidos
    dentro de una categoría de BCRPData.

    Ejemplo:

    /mensuales/inflacion

        -> Índice Dic.2021 = 100
        -> Variación mensual
        -> Variación acumulada
        -> Variación 12 meses
        -> etc.

    El descubrimiento utiliza únicamente
    enlaces reales presentes en BCRPData.
    """

    BASE_HOST = (
        "estadisticas.bcrp.gob.pe"
    )

    DATASET_COUNT_PATTERN = re.compile(
        r"\s*-\s*"
        r"\((\d+)\s+series?\)",
        flags=re.IGNORECASE,
    )

    CATEGORY_COUNT_PATTERN = re.compile(
        r"\s*\((\d+)\s+series?\)\s*$",
        flags=re.IGNORECASE,
    )

    def __init__(
        self,
        timeout: float = 30.0,
    ) -> None:
        self.timeout = timeout

    @staticmethod
    def _normalize_text(
        value: str,
    ) -> str:
        return " ".join(
            value.split()
        ).strip()

    @staticmethod
    def _canonical_url(
        url: str,
    ) -> str:
        parsed = urlparse(url)

        return urlunparse(
            (
                parsed.scheme,
                parsed.netloc,
                parsed.path.rstrip("/"),
                "",
                "",
                "",
            )
        )

    @classmethod
    def _validate_url(
        cls,
        url: str,
    ) -> None:
        parsed = urlparse(url)

        host = (
            parsed.hostname or ""
        ).casefold()

        if host != cls.BASE_HOST:
            raise BCRPError(
                "La URL no pertenece "
                "a BCRPData."
            )

        try:
            (
                BCRPFrequencyDiscovery
                ._frequency_from_url(
                    url
                )
            )
        except BCRPError as exc:
            raise BCRPError(
                "La URL no corresponde "
                "a una categoría o dataset "
                "válido de BCRPData."
            ) from exc

    @classmethod
    def _extract_category_info(
        cls,
        soup: BeautifulSoup,
    ) -> tuple[
        str,
        int | None,
    ]:
        heading = soup.find("h1")

        if heading is None:
            return (
                "Categoría BCRP",
                None,
            )

        text = cls._normalize_text(
            heading.get_text(
                " ",
                strip=True,
            )
        )

        match = (
            cls.CATEGORY_COUNT_PATTERN
            .search(text)
        )

        if match is None:
            return text, None

        count = int(
            match.group(1)
        )

        name = (
            cls.CATEGORY_COUNT_PATTERN
            .sub(
                "",
                text,
            )
            .strip()
        )

        return name, count

    @classmethod
    def _extract_dataset_info(
        cls,
        text: str,
    ) -> tuple[
        str,
        int,
    ] | None:
        normalized = (
            cls._normalize_text(
                text
            )
        )

        match = (
            cls.DATASET_COUNT_PATTERN
            .search(normalized)
        )

        if match is None:
            return None

        count = int(
            match.group(1)
        )

        name = (
            cls.DATASET_COUNT_PATTERN
            .sub(
                "",
                normalized,
            )
            .strip()
        )

        # Algunas páginas pueden mostrar
        # texto auxiliar junto al título.
        name = re.sub(
            r"\s+Ver\s+Anexo\s*$",
            "",
            name,
            flags=re.IGNORECASE,
        ).strip()

        if not name:
            return None

        return name, count

    @classmethod
    def parse_html(
        cls,
        *,
        source_url: str,
        html: str | bytes,
    ) -> BCRPDatasetDiscoveryResult:
        """
        Analiza HTML previamente descargado.

        Esto permite probar el parser sin
        depender de internet.
        """

        cls._validate_url(
            source_url
        )

        source_frequency = (
            BCRPFrequencyDiscovery
            ._frequency_from_url(
                source_url
            )
        )

        source_canonical = (
            cls._canonical_url(
                source_url
            )
        )

        soup = BeautifulSoup(
            html,
            "lxml",
        )

        (
            category_name,
            category_series_count,
        ) = cls._extract_category_info(
            soup
        )

        discovered: dict[
            str,
            BCRPDatasetOption,
        ] = {}

        # Las páginas de categoría BCRP
        # presentan cada dataset mediante
        # un H2 enlazado a su página
        # específica.
        for heading in soup.find_all(
            ["h2", "h3"],
        ):
            anchor = heading.find(
                "a",
                href=True,
            )

            if anchor is None:
                continue

            dataset_info = (
                cls._extract_dataset_info(
                    anchor.get_text(
                        " ",
                        strip=True,
                    )
                )
            )

            if dataset_info is None:
                continue

            (
                dataset_name,
                series_count,
            ) = dataset_info

            href = str(
                anchor.get("href")
            ).strip()

            if not href:
                continue

            target_url = urljoin(
                source_url,
                href,
            )

            target_host = (
                urlparse(
                    target_url
                ).hostname
                or ""
            ).casefold()

            if target_host != cls.BASE_HOST:
                continue

            try:
                target_frequency = (
                    BCRPFrequencyDiscovery
                    ._frequency_from_url(
                        target_url
                    )
                )
            except BCRPError:
                continue

            # Un dataset encontrado dentro
            # de la categoría debe pertenecer
            # a la misma frecuencia.
            if (
                target_frequency
                != source_frequency
            ):
                continue

            canonical = (
                cls._canonical_url(
                    target_url
                )
            )

            discovered[
                canonical
            ] = BCRPDatasetOption(
                name=dataset_name,
                series_count=series_count,
                url=canonical,
                frequency=(
                    source_frequency
                ),
            )

        # Si source_url ya era una página
        # específica de dataset, normalmente
        # el H2 no contiene enlace.
        #
        # En ese caso devolvemos esa misma
        # página como único dataset para
        # mantener el endpoint tolerante
        # tanto a categorías como a datasets.
        if not discovered:
            for heading in soup.find_all(
                ["h2", "h3"],
            ):
                dataset_info = (
                    cls._extract_dataset_info(
                        heading.get_text(
                            " ",
                            strip=True,
                        )
                    )
                )

                if dataset_info is None:
                    continue

                (
                    dataset_name,
                    series_count,
                ) = dataset_info

                discovered[
                    source_canonical
                ] = BCRPDatasetOption(
                    name=dataset_name,
                    series_count=series_count,
                    url=source_canonical,
                    frequency=(
                        source_frequency
                    ),
                )

                break

        datasets = list(
            discovered.values()
        )

        if not datasets:
            raise BCRPError(
                "No fue posible identificar "
                "datasets en la página BCRP."
            )
        if category_series_count is None:
            category_series_count = sum(
                dataset.series_count
                for dataset in datasets
            )

        return BCRPDatasetDiscoveryResult(
            source_url=source_canonical,
            category_name=category_name,
            frequency=source_frequency,
            category_series_count=(
                category_series_count
            ),
            dataset_count=len(
                datasets
            ),
            datasets=datasets,
        )

    async def discover(
        self,
        url: str,
    ) -> BCRPDatasetDiscoveryResult:
        """
        Descarga una categoría o dataset
        BCRP y descubre las variantes
        disponibles.
        """

        self._validate_url(url)

        headers = {
            "User-Agent": (
                "Mozilla/5.0 "
                "AutomatizadorCSV/0.4"
            ),
            "Accept": (
                "text/html,"
                "application/xhtml+xml"
            ),
        }

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout,
                follow_redirects=True,
                headers=headers,
            ) as client:
                response = (
                    await client.get(
                        url
                    )
                )

                response.raise_for_status()

        except httpx.HTTPError as exc:
            raise BCRPError(
                "No fue posible consultar "
                "los datasets disponibles "
                "en BCRPData."
            ) from exc

        return self.parse_html(
            source_url=str(
                response.url
            ),
            html=response.content,
        )