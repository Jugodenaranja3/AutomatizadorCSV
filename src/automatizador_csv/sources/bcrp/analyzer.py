from __future__ import annotations

import re
from urllib.parse import (
    urljoin,
    urlparse,
)

import httpx
from bs4 import (
    BeautifulSoup,
    NavigableString,
)

from .exceptions import (
    BCRPError,
    BCRPParseError,
    BCRPRequestError,
    InvalidBCRPUrlError,
)
from .frequency_discovery import (
    BCRPFrequencyDiscovery,
)
from .models import (
    BCRPDataset,
    BCRPSeries,
)


class BCRPAnalyzer:
    """
    Analiza páginas de series de BCRPData.

    Responsabilidad:

    - validar URL;
    - detectar frecuencia;
    - detectar nombre del dataset;
    - descubrir códigos;
    - descubrir nombres;
    - conservar periodos originales;
    - conservar última actualización;
    - conservar URL individual.

    IMPORTANTE:

    Este analizador NO interpreta los periodos.

    Ejemplos válidos que simplemente conserva:

        mensual:
            May-2005
            Ago-2026

        anual:
            1926
            2025

        trimestral:
            formato que entregue BCRP

    La interpretación temporal corresponde
    posteriormente al pipeline específico
    de cada frecuencia.
    """

    BASE_HOST = (
        "estadisticas.bcrp.gob.pe"
    )

    INDEX_URL = (
        "https://estadisticas.bcrp.gob.pe/"
        "estadisticas/series/index"
    )

    FREQUENCY_LABELS = {
        "diaria": "Diarias",
        "semanal": "Semanales",
        "mensual": "Mensuales",
        "trimestral": "Trimestrales",
        "anual": "Anuales",
    }

    FREQUENCY_MAP = {
        "diarias": "diaria",
        "semanales": "semanal",
        "mensuales": "mensual",
        "trimestrales": "trimestral",
        "anuales": "anual",
    }

    SERIES_CODE_PATTERN = re.compile(
        r"\b[A-Z]{2}\d{5}[A-Z]{2}\b"
    )

    DATASET_HEADING_PATTERN = re.compile(
        r"^(?P<name>.+?)"
        r"\s*-\s*"
        r"\((?P<count>\d+)\s+series?\)"
        r"\s*$",
        flags=re.IGNORECASE,
    )

    GENERIC_HEADING_PATTERN = re.compile(
        r"^Series\s+"
        r"(Diarias|Semanales|Mensuales|"
        r"Trimestrales|Anuales)"
        r"\s*\(\d+\s+series?\)"
        r"\s*$",
        flags=re.IGNORECASE,
    )

    UPDATE_DATE_PATTERN = re.compile(
        r"^\d{2}-\d{2}-\d{4}$"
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

    @classmethod
    def _validate_url(
        cls,
        url: str,
    ) -> str:
        """
        Valida una URL BCRP y devuelve
        la frecuencia detectada.
        """

        parsed = urlparse(url)

        host = (
            parsed.hostname or ""
        ).casefold()

        if host != cls.BASE_HOST:
            raise InvalidBCRPUrlError(
                "La URL no pertenece a "
                "BCRPData."
            )

        parts = [
            part
            for part
            in parsed.path.split("/")
            if part
        ]

        try:
            series_index = (
                parts.index("series")
            )
        except ValueError as exc:
            raise InvalidBCRPUrlError(
                "La URL no corresponde "
                "a una página de series "
                "de BCRPData."
            ) from exc

        frequency_index = (
            series_index + 1
        )

        if (
            frequency_index
            >= len(parts)
        ):
            raise InvalidBCRPUrlError(
                "La URL no contiene "
                "una frecuencia BCRP."
            )

        frequency_path = (
            parts[
                frequency_index
            ].casefold()
        )

        frequency = (
            cls.FREQUENCY_MAP.get(
                frequency_path
            )
        )

        if frequency is None:
            raise InvalidBCRPUrlError(
                "La frecuencia indicada "
                "en la URL BCRP no es "
                "reconocida."
            )

        return frequency
    
    @classmethod
    def validate_url(
        cls,
        url: str,
    ) -> str:
        """
        Interfaz pública compatible con
        versiones anteriores del analizador.
        """

        return cls._validate_url(
            url
        )

    @classmethod
    def _extract_dataset_name(
        cls,
        soup: BeautifulSoup,
        *,
        parsed_series_count: int,
    ) -> str:
        """
        Busca el nombre específico del dataset.

        Prioriza encabezados como:

        Índices fin de periodo
        (variación porcentual) - (9 series)

        por encima de encabezados genéricos:

        Series Anuales (9 series)
        """

        candidates: list[
            tuple[
                str,
                int,
            ]
        ] = []

        for heading in soup.find_all(
            ["h1", "h2", "h3"]
        ):
            text = (
                cls._normalize_text(
                    heading.get_text(
                        " ",
                        strip=True,
                    )
                )
            )

            if not text:
                continue

            if (
                cls.GENERIC_HEADING_PATTERN
                .match(text)
            ):
                continue

            match = (
                cls.DATASET_HEADING_PATTERN
                .match(text)
            )

            if match is None:
                continue

            name = (
                match.group("name")
                .strip()
            )

            count = int(
                match.group("count")
            )

            candidates.append(
                (
                    name,
                    count,
                )
            )

        # Primero intentamos encontrar
        # exactamente el encabezado cuya
        # cantidad coincide con las series
        # realmente descubiertas.
        for (
            name,
            count,
        ) in candidates:
            if (
                count
                == parsed_series_count
            ):
                return name

        # En una página específica normalmente
        # existe un único encabezado específico.
        if candidates:
            return candidates[0][0]

        # Fallback:
        # breadcrumb / title.
        title = soup.find("title")

        if title is not None:
            text = (
                cls._normalize_text(
                    title.get_text(
                        " ",
                        strip=True,
                    )
                )
            )

            if text:
                return text

        raise BCRPParseError(
            "No fue posible identificar "
            "el nombre del dataset BCRP."
        )

    @classmethod
    def _extract_result_url(
        cls,
        *,
        row,
        code: str,
        source_url: str,
    ) -> str:
        """
        Obtiene la URL individual de la serie
        a partir de los enlaces reales de la fila.
        """

        for anchor in row.find_all(
            "a",
            href=True,
        ):
            href = str(
                anchor.get("href")
            ).strip()

            text = (
                cls._normalize_text(
                    anchor.get_text(
                        " ",
                        strip=True,
                    )
                )
            )

            if (
                code in href
                or text == code
            ):
                return urljoin(
                    source_url,
                    href,
                )

        return ""

    @classmethod
    def _extract_series_name(
        cls,
        *,
        row,
        code: str,
        cell_values: list[str],
        code_index: int,
    ) -> str:
        """
        Obtiene el nombre descriptivo de la serie
        usando la estructura de columnas BCRP.

        Después del código se espera:

        nombre
        inicio
        fin
        última actualización

        No se utiliza heurística por longitud,
        porque podría mezclar series cuando
        existen estructuras HTML contenedoras.
        """

        values_after_code = (
            cell_values[
                code_index + 1:
            ]
        )

        if len(
            values_after_code
        ) >= 4:
            name_parts = (
                values_after_code[:-3]
            )

            name = (
                cls._normalize_text(
                    " ".join(
                        name_parts
                    )
                )
            )

            if name:
                return name

        # Fallback conservador:
        # buscar un enlace descriptivo cuyo
        # destino pertenezca al código actual.
        for anchor in row.find_all(
            "a",
            href=True,
            recursive=False,
        ):
            href = str(
                anchor.get("href")
            )

            text = (
                cls._normalize_text(
                    anchor.get_text(
                        " ",
                        strip=True,
                    )
                )
            )

            if (
                text
                and text != code
                and code in href
            ):
                return text

        raise BCRPParseError(
            "No fue posible identificar "
            f"el nombre de la serie {code}."
        )

    @classmethod
    def _resolve_series_scope(
        cls,
        *,
        soup: BeautifulSoup,
        source_url: str,
    ):
        """
        Limita el análisis al bloque del dataset
        correspondiente a la URL solicitada.

        Algunas páginas BCRP contienen varios datasets
        dentro del mismo HTML. En esos casos no se deben
        mezclar las series de bloques vecinos.
        """

        parsed_source = urlparse(
            source_url
        )

        source_canonical = (
            f"{parsed_source.scheme.casefold()}://"
            f"{parsed_source.netloc.casefold()}"
            f"{parsed_source.path.rstrip('/')}"
        )

        for heading in soup.find_all(
            ["h2", "h3"]
        ):
            anchor = heading.find(
                "a",
                href=True,
            )

            if anchor is None:
                continue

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

            target_canonical = (
                f"{parsed_target.scheme.casefold()}://"
                f"{parsed_target.netloc.casefold()}"
                f"{parsed_target.path.rstrip('/')}"
            )

            if (
                target_canonical
                != source_canonical
            ):
                continue

            # Buscamos la primera tabla perteneciente
            # a este encabezado, pero nunca atravesamos
            # el siguiente dataset.
            for element in heading.find_all_next(
                ["table", "h2", "h3"]
            ):
                if element.name in (
                    "h2",
                    "h3",
                ):
                    break

                if element.name == "table":
                    return element

        # Páginas específicas normales:
        # conservar el comportamiento existente.
        return soup


    @classmethod
    def _parse_series(
        cls,
        *,
        soup: BeautifulSoup,
        source_url: str,
    ) -> list[BCRPSeries]:
        """
        Descubre las filas de series.

        No aplica reglas temporales.

        Los periodos se conservan exactamente
        como aparecen en BCRP.
        """

        series: list[
            BCRPSeries
        ] = []

        seen_codes: set[str] = set()

        series_scope = (
            cls._resolve_series_scope(
                soup=soup,
                source_url=source_url,
            )
        )

        for row in series_scope.find_all(
            "tr"
        ):
            cells = row.find_all(
                ["td", "th"],
                recursive=False,
            )

            if not cells:
                continue

            cell_values = [
                cls._normalize_text(
                    cell.get_text(
                        " ",
                        strip=True,
                    )
                )
                for cell in cells
            ]

            cell_values = [
                value
                for value
                in cell_values
                if value
            ]

            if not cell_values:
                continue

            row_text = (
                cls._normalize_text(
                    row.get_text(
                        " ",
                        strip=True,
                    )
                )
            )

            code_match = (
                cls.SERIES_CODE_PATTERN
                .search(row_text)
            )

            if code_match is None:
                continue

            code = (
                code_match.group(0)
            )

            if code in seen_codes:
                continue

            code_index: int | None = None

            for index, value in enumerate(
                cell_values
            ):
                if (
                    code == value
                    or code in value
                ):
                    code_index = index
                    break

            if code_index is None:
                continue

            values_after_code = (
                cell_values[
                    code_index + 1:
                ]
            )

            # Después del código esperamos
            # como mínimo:
            #
            # nombre
            # inicio
            # fin
            # última actualización
            #
            # El formato del inicio/fin puede
            # cambiar según la frecuencia.
            if len(
                values_after_code
            ) < 4:
                continue

            last_update = (
                values_after_code[-1]
            )

            end_period = (
                values_after_code[-2]
            )

            start_period = (
                values_after_code[-3]
            )

            # La actualización sí tiene una
            # estructura uniforme en las
            # páginas observadas de BCRP.
            #
            # Si en el futuro cambia, seguimos
            # conservando el valor sin impedir
            # el descubrimiento.
            if not (
                cls.UPDATE_DATE_PATTERN
                .match(last_update)
            ):
                last_update = (
                    values_after_code[-1]
                )

            name = (
                cls._extract_series_name(
                    row=row,
                    code=code,
                    cell_values=(
                        cell_values
                    ),
                    code_index=(
                        code_index
                    ),
                )
            )

            result_url = (
                cls._extract_result_url(
                    row=row,
                    code=code,
                    source_url=(
                        source_url
                    ),
                )
            )

            series.append(
                BCRPSeries(
                    code=code,
                    name=name,
                    start_period=(
                        start_period
                    ),
                    end_period=(
                        end_period
                    ),
                    last_update=(
                        last_update
                    ),
                    result_url=(
                        result_url
                    ),
                )
            )

            seen_codes.add(
                code
            )

        if not series:
            raise BCRPParseError(
                "No se encontraron series "
                "estadísticas en la página."
            )

        return series

    @staticmethod
    def _series_slug(
        url: str,
    ) -> str:
        parts = [
            part
            for part in urlparse(
                url
            ).path.split("/")
            if part
        ]

        if not parts:
            return ""

        return parts[-1].casefold()

    @classmethod
    def _index_category_context(
        cls,
        *,
        index_html: str | bytes,
        candidate_slugs: list[str],
    ) -> tuple[
        str | None,
        str | None,
    ]:
        """
        Busca la categoría real y su grupo padre
        en el índice oficial de BCRPData.

        El índice puede enlazar una frecuencia
        distinta de la que se está procesando,
        por eso se compara el slug estable de
        categoría y no el href completo.
        """

        soup = BeautifulSoup(
            index_html,
            "lxml",
        )

        wanted = {
            slug.casefold()
            for slug in candidate_slugs
            if slug
        }

        if not wanted:
            return (None, None)

        for anchor in soup.find_all(
            "a",
            href=True,
        ):
            target_url = urljoin(
                cls.INDEX_URL,
                str(
                    anchor.get("href")
                ).strip(),
            )

            if (
                cls._series_slug(
                    target_url
                )
                not in wanted
            ):
                continue

            category = cls._normalize_text(
                anchor.get_text(
                    " ",
                    strip=True,
                )
            )

            container = anchor.find_parent(
                "td"
            )

            group = None

            if container is not None:
                for sibling in (
                    anchor.previous_siblings
                ):
                    if isinstance(
                        sibling,
                        NavigableString,
                    ):
                        text = (
                            cls._normalize_text(
                                str(sibling)
                            )
                        )

                    else:
                        if (
                            getattr(
                                sibling,
                                "name",
                                None,
                            )
                            == "a"
                        ):
                            continue

                        text = (
                            cls._normalize_text(
                                sibling.get_text(
                                    " ",
                                    strip=True,
                                )
                            )
                        )

                    if not text:
                        continue

                    match = re.fullmatch(
                        (
                            r"(.+?)"
                            r"\s*\(\d+\)"
                            r"\s*"
                        ),
                        text,
                    )

                    if match is None:
                        continue

                    candidate = (
                        match.group(1)
                        .strip()
                    )

                    if (
                        candidate.casefold()
                        == "categorías"
                    ):
                        continue

                    group = candidate
                    break

            return (group, category)

        return (None, None)

    @classmethod
    def _build_navigation_path(
        cls,
        *,
        source_url: str,
        page_html: str | bytes,
        dataset: BCRPDataset,
        index_html: str | bytes | None,
    ) -> tuple[str, ...]:
        """
        Construye una ruta DataX únicamente con
        navegación publicada por BCRPData.

        La consulta al índice es enriquecimiento:
        si falla, el procesamiento del dataset no
        debe quedar bloqueado.
        """

        candidate_slugs: list[str] = []

        try:
            discovery = (
                BCRPFrequencyDiscovery
                .parse_html(
                    source_url=source_url,
                    html=page_html,
                )
            )

            current = [
                option
                for option in discovery.frequencies
                if option.is_current
            ]

            ordered = (
                current
                + [
                    option
                    for option in discovery.frequencies
                    if not option.is_current
                ]
            )

            for option in ordered:
                slug = cls._series_slug(
                    option.url
                )

                if (
                    slug
                    and slug not in candidate_slugs
                ):
                    candidate_slugs.append(
                        slug
                    )

        except BCRPError:
            pass

        source_slug = cls._series_slug(
            source_url
        )

        if (
            source_slug
            and source_slug not in candidate_slugs
        ):
            candidate_slugs.append(
                source_slug
            )

        group = None
        category = None

        if index_html is not None:
            (
                group,
                category,
            ) = cls._index_category_context(
                index_html=index_html,
                candidate_slugs=(
                    candidate_slugs
                ),
            )

        path = [
            "Consulta de Series",
        ]

        if category:
            path.append(
                "Por Categoría"
            )

            if group:
                path.append(group)

            path.append(category)

        frequency_label = (
            cls.FREQUENCY_LABELS.get(
                dataset.frequency
            )
        )

        if frequency_label:
            path.append(
                frequency_label
            )

        series_word = (
            "serie"
            if dataset.series_count == 1
            else "series"
        )

        path.append(
            f"{dataset.dataset_name} - "
            f"({dataset.series_count} "
            f"{series_word})"
        )

        return tuple(path)

    @classmethod
    def parse_html(
        cls,
        *,
        html: str | bytes,
        source_url: str | None = None,
        url: str | None = None,
    ) -> BCRPDataset:
        """
        Analiza HTML BCRP previamente descargado.

        Mantiene compatibilidad con las dos
        formas utilizadas en el proyecto:

            parse_html(
                url="...",
                html="...",
            )

        y:

            parse_html(
                source_url="...",
                html="...",
            )
        """

        resolved_url = (
            source_url
            if source_url is not None
            else url
        )

        if resolved_url is None:
            raise InvalidBCRPUrlError(
                "Debe proporcionar una URL "
                "de BCRPData."
            )

        frequency = (
            cls._validate_url(
                resolved_url
            )
        )

        soup = BeautifulSoup(
            html,
            "lxml",
        )

        series = cls._parse_series(
            soup=soup,
            source_url=resolved_url,
        )

        dataset_name = (
            cls._extract_dataset_name(
                soup,
                parsed_series_count=(
                    len(series)
                ),
            )
        )

        return BCRPDataset(
            source="BCRP",
            frequency=frequency,
            dataset_name=(
                dataset_name
            ),
            series_count=len(
                series
            ),
            source_url=(
                resolved_url
            ),
            series=series,
        )

    async def analyze(
        self,
        url: str,
    ) -> BCRPDataset:
        """
        Descarga y analiza una página
        específica de series BCRP.
        """

        self._validate_url(
            url
        )

        headers = {
            "User-Agent": (
                "Mozilla/5.0 "
                "AutomatizadorCSV/0.5"
            ),
            "Accept": (
                "text/html,"
                "application/xhtml+xml"
            ),
        }

        index_html = None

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

                # La ruta de navegación es
                # enriquecimiento de metadata.
                # Un fallo transitorio del índice
                # no debe impedir el aplanado.
                try:
                    index_response = (
                        await client.get(
                            self.INDEX_URL
                        )
                    )

                    index_response.raise_for_status()
                    index_html = (
                        index_response.content
                    )

                except httpx.HTTPError:
                    index_html = None

        except httpx.HTTPError as exc:
            raise BCRPRequestError(
                "No fue posible consultar "
                "la página de BCRPData."
            ) from exc

        try:
            dataset = self.parse_html(
                source_url=str(
                    response.url
                ),
                html=response.content,
            )

            navigation_path = (
                self._build_navigation_path(
                    source_url=str(
                        response.url
                    ),
                    page_html=(
                        response.content
                    ),
                    dataset=dataset,
                    index_html=index_html,
                )
            )

            return dataset.model_copy(
                update={
                    "navigation_path": (
                        navigation_path
                    ),
                }
            )

        except (
            InvalidBCRPUrlError,
            BCRPParseError,
        ):
            raise

        except Exception as exc:
            raise BCRPParseError(
                "No fue posible interpretar "
                "la página de BCRPData."
            ) from exc
