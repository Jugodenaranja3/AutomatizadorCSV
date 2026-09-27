from __future__ import annotations

from urllib.parse import (
    urljoin,
    urlparse,
)

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel

from .exceptions import BCRPError


class BCRPFrequencyOption(BaseModel):
    key: str
    label: str
    url: str
    is_current: bool


class BCRPFrequencyDiscoveryResult(BaseModel):
    source: str = "BCRP"
    source_url: str
    current_frequency: str
    frequencies: list[BCRPFrequencyOption]


class BCRPFrequencyDiscovery:
    """
    Descubre las frecuencias realmente
    disponibles en una página de BCRPData.

    No construye URLs por suposición.

    Lee los enlaces que BCRP muestra
    realmente en la navegación:

    DIARIAS
    SEMANALES
    MENSUALES
    TRIMESTRALES
    ANUALES
    """

    BASE_HOST = (
        "estadisticas.bcrp.gob.pe"
    )

    FREQUENCIES = {
        "diarias": (
            "diaria",
            "Diaria",
        ),
        "semanales": (
            "semanal",
            "Semanal",
        ),
        "mensuales": (
            "mensual",
            "Mensual",
        ),
        "trimestrales": (
            "trimestral",
            "Trimestral",
        ),
        "anuales": (
            "anual",
            "Anual",
        ),
    }

    ORDER = {
        "diaria": 1,
        "semanal": 2,
        "mensual": 3,
        "trimestral": 4,
        "anual": 5,
    }

    def __init__(
        self,
        timeout: float = 30.0,
    ) -> None:
        self.timeout = timeout

    @classmethod
    def _validate_url(
        cls,
        url: str,
    ) -> None:
        parsed = urlparse(url)

        host = (
            parsed.hostname or ""
        ).lower()

        if host != cls.BASE_HOST:
            raise BCRPError(
                "La URL no pertenece a "
                "BCRPData."
            )

        path_parts = [
            part
            for part in parsed.path.split(
                "/"
            )
            if part
        ]

        try:
            series_index = (
                path_parts.index(
                    "series"
                )
            )
        except ValueError as exc:
            raise BCRPError(
                "La URL no corresponde "
                "a una página de series "
                "de BCRPData."
            ) from exc

        frequency_index = (
            series_index + 1
        )

        if (
            frequency_index
            >= len(path_parts)
        ):
            raise BCRPError(
                "La URL no contiene "
                "una frecuencia BCRP."
            )

        frequency_path = (
            path_parts[
                frequency_index
            ].casefold()
        )

        if (
            frequency_path
            not in cls.FREQUENCIES
        ):
            raise BCRPError(
                "La frecuencia de la URL "
                "no es reconocida."
            )

    @classmethod
    def _frequency_from_url(
        cls,
        url: str,
    ) -> str:
        cls._validate_url(url)

        parsed = urlparse(url)

        path_parts = [
            part
            for part in parsed.path.split(
                "/"
            )
            if part
        ]

        series_index = (
            path_parts.index("series")
        )

        frequency_path = (
            path_parts[
                series_index + 1
            ].casefold()
        )

        key, _ = (
            cls.FREQUENCIES[
                frequency_path
            ]
        )

        return key

    @classmethod
    def parse_html(
        cls,
        *,
        source_url: str,
        html: str,
    ) -> BCRPFrequencyDiscoveryResult:
        """
        Analiza HTML ya descargado.

        Está separado de la llamada HTTP
        para poder probar la lógica sin
        depender de internet.
        """

        cls._validate_url(
            source_url
        )

        current_frequency = (
            cls._frequency_from_url(
                source_url
            )
        )

        soup = BeautifulSoup(
            html,
            "lxml",
        )

        discovered: dict[
            str,
            BCRPFrequencyOption,
        ] = {}

        for anchor in soup.find_all(
            "a",
            href=True,
        ):
            text = " ".join(
                anchor.get_text(
                    " ",
                    strip=True,
                ).split()
            ).casefold()

            if text not in cls.FREQUENCIES:
                continue

            key, label = (
                cls.FREQUENCIES[text]
            )

            href = str(
                anchor.get("href")
            ).strip()

            if not href:
                continue

            target_url = urljoin(
                source_url,
                href,
            )

            parsed_target = urlparse(
                target_url
            )

            target_host = (
                parsed_target.hostname
                or ""
            ).lower()

            if (
                target_host
                != cls.BASE_HOST
            ):
                continue

            try:
                target_frequency = (
                    cls._frequency_from_url(
                        target_url
                    )
                )
            except BCRPError:
                continue

            if (
                target_frequency
                != key
            ):
                continue

            discovered[key] = (
                BCRPFrequencyOption(
                    key=key,
                    label=label,
                    url=target_url,
                    is_current=(
                        key
                        == current_frequency
                    ),
                )
            )

        # Algunas páginas podrían no
        # mostrar pestaña para la propia
        # frecuencia.
        #
        # La frecuencia actual siempre es
        # válida porque proviene de la URL
        # que acabamos de analizar.
        if (
            current_frequency
            not in discovered
        ):
            current_plural = next(
                plural
                for (
                    plural,
                    (
                        key,
                        _label,
                    ),
                ) in (
                    cls.FREQUENCIES.items()
                )
                if (
                    key
                    == current_frequency
                )
            )

            (
                current_key,
                current_label,
            ) = cls.FREQUENCIES[
                current_plural
            ]

            discovered[
                current_frequency
            ] = (
                BCRPFrequencyOption(
                    key=current_key,
                    label=current_label,
                    url=source_url,
                    is_current=True,
                )
            )

        frequencies = sorted(
            discovered.values(),
            key=lambda item: (
                cls.ORDER.get(
                    item.key,
                    999,
                )
            ),
        )

        return (
            BCRPFrequencyDiscoveryResult(
                source_url=source_url,
                current_frequency=(
                    current_frequency
                ),
                frequencies=frequencies,
            )
        )

    async def discover(
        self,
        url: str,
    ) -> BCRPFrequencyDiscoveryResult:
        """
        Descarga una página BCRP y
        descubre las frecuencias reales
        expuestas por su navegación.
        """

        self._validate_url(url)

        headers = {
            "User-Agent": (
                "Mozilla/5.0 "
                "AutomatizadorCSV/0.3"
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
                    await client.get(url)
                )

                response.raise_for_status()

        except httpx.HTTPError as exc:
            raise BCRPError(
                "No fue posible consultar "
                "las frecuencias disponibles "
                "en BCRPData."
            ) from exc

        return self.parse_html(
            source_url=str(
                response.url
            ),
            html=response.text,
        )