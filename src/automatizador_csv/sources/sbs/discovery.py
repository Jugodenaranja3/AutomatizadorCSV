from __future__ import annotations

from dataclasses import replace
from pathlib import PurePosixPath
from urllib.parse import (
    parse_qs,
    urljoin,
    urlparse,
)
import unicodedata

import httpx
from bs4 import BeautifulSoup

from .exceptions import (
    SBSDiscoveryError,
    SBSRequestError,
)
from .models import (
    SBSDiscoveryResult,
    SBSPeriodResource,
)


class SBSResourceDiscovery:
    SYSTEM_INDEX_URL = (
        "https://www.sbs.gob.pe/"
        "app/stats_net/stats/"
        "EstadisticaSistemaFinanciero.aspx"
    )

    SYSTEM_INDEX_FALLBACK_URL = (
        "https://www.sbs.gob.pe/"
        "app/stats/"
        "EstadisticaSistemaFinanciero.asp"
    )

    NAVIGATION_ROOT_LABEL = (
        "Información por Tipo de Institución Financiera"
    )

    """
    Descubre los XLS que SBS publica
    realmente para un reporte.

    No construye URLs hipotéticas.

    La página oficial SBS es la autoridad
    sobre qué periodos existen.
    """

    SOURCE = "SBS"

    MONTHS = {
        "enero": (
            1,
            "Enero",
        ),
        "febrero": (
            2,
            "Febrero",
        ),
        "marzo": (
            3,
            "Marzo",
        ),
        "abril": (
            4,
            "Abril",
        ),
        "mayo": (
            5,
            "Mayo",
        ),
        "junio": (
            6,
            "Junio",
        ),
        "julio": (
            7,
            "Julio",
        ),
        "agosto": (
            8,
            "Agosto",
        ),
        "setiembre": (
            9,
            "Setiembre",
        ),
        "septiembre": (
            9,
            "Setiembre",
        ),
        "octubre": (
            10,
            "Octubre",
        ),
        "noviembre": (
            11,
            "Noviembre",
        ),
        "diciembre": (
            12,
            "Diciembre",
        ),
    }

    def __init__(
        self,
        timeout_seconds: float = 30.0,
    ) -> None:
        self.timeout_seconds = (
            timeout_seconds
        )

    async def discover(
        self,
        source_url: str,
    ) -> SBSDiscoveryResult:
        self._validate_sbs_url(
            source_url
        )

        try:
            async with (
                httpx.AsyncClient(
                    timeout=(
                        self.timeout_seconds
                    ),
                    follow_redirects=True,
                    headers={
                        "User-Agent": (
                            "Mozilla/5.0 "
                            "(compatible; "
                            "AutomatizadorCSV/0.1; "
                            "SBS resource discovery)"
                        )
                    },
                )
                as client
            ):
                response = (
                    await client.get(
                        source_url
                    )
                )

                response.raise_for_status()

                result = self.parse_html(
                    source_url=source_url,
                    html=response.text,
                )

                navigation_path = (
                    await self._discover_navigation_path(
                        client=client,
                        report_code=(
                            result.report_code
                        ),
                    )
                )

        except httpx.HTTPError as exc:
            raise SBSRequestError(
                "No fue posible consultar "
                "la página estadística SBS: "
                f"{exc}"
            ) from exc

        if not navigation_path:
            return result

        return replace(
            result,
            navigation_path=(
                navigation_path
            ),
        )

    async def _discover_navigation_path(
        self,
        *,
        client: httpx.AsyncClient,
        report_code: str,
    ) -> tuple[str, ...]:
        """
        Descubre la ruta institucional SBS
        desde el índice oficial.

        Si la navegación exterior no está
        disponible temporalmente, no bloquea
        el discovery de recursos XLS.
        """

        index_response = None

        for index_url in (
            self.SYSTEM_INDEX_URL,
            self.SYSTEM_INDEX_FALLBACK_URL,
        ):
            for attempt in range(2):
                try:
                    response = (
                        await client.get(
                            index_url
                        )
                    )

                    response.raise_for_status()

                    index_response = response
                    break

                except httpx.HTTPError:
                    if attempt == 0:
                        continue

            if index_response is not None:
                break

        if index_response is None:
            return ()

        candidates = (
            self._extract_institution_pages(
                source_url=(
                    str(
                        index_response.url
                    )
                ),
                html=(
                    index_response.text
                ),
            )
        )

        for (
            institution_name,
            parent_url,
        ) in candidates:

            parent_response = None

            for attempt in range(2):
                try:
                    response = (
                        await client.get(
                            parent_url
                        )
                    )

                    response.raise_for_status()

                    parent_response = response
                    break

                except httpx.HTTPError:
                    if attempt == 0:
                        continue

            if parent_response is None:
                continue

            report_name = (
                self._extract_report_from_parent(
                    source_url=(
                        str(
                            parent_response.url
                        )
                    ),
                    html=(
                        parent_response.text
                    ),
                    report_code=(
                        report_code
                    ),
                )
            )

            if report_name is None:
                continue

            return (
                self.NAVIGATION_ROOT_LABEL,
                institution_name,
                report_name,
                report_code,
            )

        return ()

    @classmethod
    def _extract_institution_pages(
        cls,
        *,
        source_url: str,
        html: str,
    ) -> list[tuple[str, str]]:
        soup = BeautifulSoup(
            html,
            "html.parser",
        )

        pages: list[
            tuple[str, str]
        ] = []

        seen_urls: set[str] = set()

        for anchor in soup.find_all(
            "a",
            href=True,
        ):
            href = str(
                anchor.get(
                    "href",
                    "",
                )
            ).strip()

            if not href:
                continue

            absolute_url = urljoin(
                source_url,
                href,
            )

            parsed = urlparse(
                absolute_url
            )

            filename = (
                PurePosixPath(
                    parsed.path
                )
                .name
                .casefold()
            )

            if filename not in {
                (
                    "estadisticaboletin"
                    "estadistico.asp"
                ),
                (
                    "estadisticaboletin"
                    "estadistico.aspx"
                ),
            }:
                continue

            query = parse_qs(
                parsed.query
            )

            if not (
                query.get("p")
                or query.get("P")
            ):
                continue

            if not cls._is_sbs_host(
                parsed.hostname
            ):
                continue

            anchor_name = " ".join(
                anchor.get_text(
                    " ",
                    strip=True,
                ).split()
            )

            heading = (
                anchor.find_previous(
                    [
                        "h1",
                        "h2",
                        "h3",
                        "h4",
                        "h5",
                        "h6",
                    ]
                )
            )

            heading_name = ""

            if heading is not None:
                heading_name = " ".join(
                    heading.get_text(
                        " ",
                        strip=True,
                    ).split()
                )

            normalized_heading = (
                cls._normalize_text(
                    heading_name
                )
                if heading_name
                else ""
            )

            normalized_anchor = (
                cls._normalize_text(
                    anchor_name
                )
                if anchor_name
                else ""
            )

            normalized_root = (
                cls._normalize_text(
                    cls.NAVIGATION_ROOT_LABEL
                )
            )

            generic_link_names = {
                "ir a la pagina",
            }

            if (
                heading_name
                and normalized_heading
                != normalized_root
            ):
                name = heading_name

            elif (
                anchor_name
                and normalized_anchor
                not in generic_link_names
            ):
                name = anchor_name

            else:
                name = (
                    heading_name
                    or anchor_name
                )

            if not name:
                continue
            if (
                absolute_url
                in seen_urls
            ):
                continue

            seen_urls.add(
                absolute_url
            )

            pages.append(
                (
                    name,
                    absolute_url,
                )
            )

        return pages

    @classmethod
    def _extract_report_from_parent(
        cls,
        *,
        source_url: str,
        html: str,
        report_code: str,
    ) -> str | None:
        soup = BeautifulSoup(
            html,
            "html.parser",
        )

        target = (
            report_code
            .strip()
            .casefold()
        )

        for anchor in soup.find_all(
            "a",
            href=True,
        ):
            href = str(
                anchor.get(
                    "href",
                    "",
                )
            ).strip()

            if not href:
                continue

            absolute_url = urljoin(
                source_url,
                href,
            )

            parsed = urlparse(
                absolute_url
            )

            if not cls._is_sbs_host(
                parsed.hostname
            ):
                continue

            query = parse_qs(
                parsed.query
            )

            raw_codes = (
                query.get("c")
                or query.get("C")
            )

            if not raw_codes:
                continue

            code = (
                raw_codes[0]
                .strip()
                .casefold()
            )

            if code != target:
                continue

            name = " ".join(
                anchor.get_text(
                    " ",
                    strip=True,
                ).split()
            )

            return (
                name
                if name
                else None
            )

        return None

    @classmethod
    def parse_html(
        cls,
        *,
        source_url: str,
        html: str,
    ) -> SBSDiscoveryResult:
        cls._validate_sbs_url(
            source_url
        )

        report_code = (
            cls._extract_report_code(
                source_url
            )
        )

        soup = BeautifulSoup(
            html,
            "html.parser",
        )

        resources: list[
            SBSPeriodResource
        ] = []

        seen_urls: set[str] = set()

        for anchor in soup.find_all(
            "a",
            href=True,
        ):
            href = str(
                anchor.get("href", "")
            ).strip()

            if not href:
                continue

            absolute_url = urljoin(
                source_url,
                href,
            )

            parsed = urlparse(
                absolute_url
            )

            if not (
                parsed.path
                .casefold()
                .endswith(".xls")
            ):
                continue

            if not cls._is_sbs_host(
                parsed.hostname
            ):
                continue

            filename = (
                PurePosixPath(
                    parsed.path
                ).name
            )

            if (
                report_code.casefold()
                not in
                filename.casefold()
            ):
                continue

            period = (
                cls._extract_period_from_path(
                    parsed.path
                )
            )

            if period is None:
                continue

            (
                year,
                month,
                month_name,
            ) = period

            if (
                absolute_url
                in seen_urls
            ):
                continue

            seen_urls.add(
                absolute_url
            )

            resources.append(
                SBSPeriodResource(
                    report_code=(
                        report_code
                    ),
                    year=year,
                    month=month,
                    month_name=(
                        month_name
                    ),
                    url=absolute_url,
                    filename=filename,
                )
            )

        resources.sort(
            key=lambda item: (
                item.year,
                item.month,
            )
        )

        if not resources:
            raise SBSDiscoveryError(
                "No se encontraron archivos "
                "XLS publicados para el "
                f"reporte SBS {report_code}."
            )

        return SBSDiscoveryResult(
            source=cls.SOURCE,
            report_code=(
                report_code
            ),
            source_url=source_url,
            resources=resources,
        )

    @classmethod
    def _extract_report_code(
        cls,
        source_url: str,
    ) -> str:
        parsed = urlparse(
            source_url
        )

        query = parse_qs(
            parsed.query
        )

        raw_codes = (
            query.get("c")
            or
            query.get("C")
        )

        if not raw_codes:
            raise SBSDiscoveryError(
                "La URL SBS no contiene "
                "el código de reporte "
                "en el parámetro 'c'."
            )

        code = (
            raw_codes[0]
            .strip()
            .upper()
        )

        if not code:
            raise SBSDiscoveryError(
                "El código del reporte SBS "
                "está vacío."
            )

        return code

    @classmethod
    def _extract_period_from_path(
        cls,
        path: str,
    ) -> tuple[
        int,
        int,
        str,
    ] | None:
        parts = [
            part
            for part
            in PurePosixPath(
                path
            ).parts
            if part
        ]

        for index, part in enumerate(
            parts
        ):
            if not (
                len(part) == 4
                and
                part.isdigit()
            ):
                continue

            year = int(part)

            if not (
                1900
                <= year
                <= 2100
            ):
                continue

            if (
                index + 1
                >= len(parts)
            ):
                continue

            normalized_month = (
                cls._normalize_text(
                    parts[
                        index + 1
                    ]
                )
            )

            month_info = (
                cls.MONTHS.get(
                    normalized_month
                )
            )

            if (
                month_info
                is None
            ):
                continue

            (
                month,
                month_name,
            ) = month_info

            return (
                year,
                month,
                month_name,
            )

        return None

    @classmethod
    def _validate_sbs_url(
        cls,
        value: str,
    ) -> None:
        parsed = urlparse(
            value
        )

        if (
            parsed.scheme
            not in {
                "http",
                "https",
            }
        ):
            raise SBSDiscoveryError(
                "La URL SBS debe usar "
                "HTTP o HTTPS."
            )

        if not cls._is_sbs_host(
            parsed.hostname
        ):
            raise SBSDiscoveryError(
                "La URL no pertenece "
                "al dominio oficial SBS."
            )

    @staticmethod
    def _is_sbs_host(
        hostname: str | None,
    ) -> bool:
        if not hostname:
            return False

        normalized = (
            hostname
            .strip()
            .casefold()
        )

        return (
            normalized
            == "sbs.gob.pe"
            or
            normalized.endswith(
                ".sbs.gob.pe"
            )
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

        return (
            without_accents
            .strip()
            .casefold()
        )