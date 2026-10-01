from __future__ import annotations

import asyncio
import json

from dataclasses import (
    dataclass,
)
from datetime import (
    date,
    timedelta,
)
from decimal import (
    Decimal,
    InvalidOperation,
)

import httpx

from .exceptions import (
    BCRPApiError,
    BCRPApiResponseError,
    BCRPParseError,
    BCRPRequestError,
)
from .results_html_parser import (
    BCRPDailyResultsParser,
)
from .models import (
    BCRPApiPeriod,
    BCRPApiResult,
    BCRPApiSeries,
)
from .time_normalizer import (
    BCRPTimeNormalizer,
)


@dataclass
class ParsedBatch:
    codes: list[str]
    series: list[BCRPApiSeries]
    periods: list[BCRPApiPeriod]


class BCRPApiClient:
    """
    Cliente para la API oficial de BCRPData.

    Responsabilidades:
    - construir URLs;
    - respetar el máximo de 10 series por consulta;
    - descargar JSON;
    - identificar correctamente cada serie aunque BCRP
      cambie el orden de respuesta;
    - consolidar múltiples lotes.

    No normaliza fechas ni valores.
    """

    BASE_URL = (
        "https://estadisticas.bcrp.gob.pe/"
        "estadisticas/series/api"
    )

    MAX_SERIES_PER_REQUEST = 10

    # Evita respuestas diarias gigantes. El rango solicitado
    # sigue siendo el mismo; solo se reparte en varias consultas.
    MAX_DAILY_DAYS_PER_REQUEST = 1825

    MAX_REQUEST_ATTEMPTS = 3
    RETRY_BACKOFF_SECONDS = 0.5

    RETRYABLE_STATUS_CODES = {
        429,
        500,
        502,
        503,
        504,
    }

    VALID_LANGUAGES = {"esp", "ing"}

    def __init__(self, timeout_seconds: float = 30.0) -> None:
        self.timeout_seconds = timeout_seconds

    @staticmethod
    def _parse_daily_api_period(
        period: str,
    ) -> date:
        try:
            year, month, day = (
                int(part)
                for part in period.split("-")
            )
            return date(year, month, day)

        except (
            AttributeError,
            TypeError,
            ValueError,
        ) as exc:
            raise BCRPApiError(
                "Periodo diario API inválido: "
                f"{period}. "
                "El formato esperado es YYYY-M-D."
            ) from exc

    @staticmethod
    def _format_daily_api_period(
        value: date,
    ) -> str:
        return (
            f"{value.year}-"
            f"{value.month}-"
            f"{value.day}"
        )

    @classmethod
    def split_period_range(
        cls,
        *,
        start_period: str | None,
        end_period: str | None,
        frequency: str | None = None,
    ) -> list[
        tuple[
            str | None,
            str | None,
        ]
    ]:
        if (
            start_period is None
            or end_period is None
        ):
            return [
                (
                    start_period,
                    end_period,
                )
            ]

        normalized_frequency = (
            frequency.strip().casefold()
            if isinstance(frequency, str)
            else None
        )

        is_daily = (
            normalized_frequency == "diaria"
        )

        if normalized_frequency is None:
            is_daily = (
                start_period.count("-") == 2
                and end_period.count("-") == 2
            )

        if not is_daily:
            return [
                (
                    start_period,
                    end_period,
                )
            ]

        start_date = (
            cls._parse_daily_api_period(
                start_period
            )
        )
        end_date = (
            cls._parse_daily_api_period(
                end_period
            )
        )

        if start_date > end_date:
            raise BCRPApiError(
                "El periodo diario inicial "
                "no puede ser posterior "
                "al periodo final."
            )

        ranges: list[
            tuple[str, str]
        ] = []

        current = start_date
        max_span = timedelta(
            days=(
                cls
                .MAX_DAILY_DAYS_PER_REQUEST
                - 1
            )
        )

        while current <= end_date:
            chunk_end = min(
                current + max_span,
                end_date,
            )

            ranges.append(
                (
                    cls._format_daily_api_period(
                        current
                    ),
                    cls._format_daily_api_period(
                        chunk_end
                    ),
                )
            )

            current = (
                chunk_end
                + timedelta(days=1)
            )

        return ranges

    async def _sleep_before_retry(
        self,
        attempt: int,
    ) -> None:
        delay = (
            self.RETRY_BACKOFF_SECONDS
            * (2 ** (attempt - 1))
        )

        if delay > 0:
            await asyncio.sleep(delay)


    @staticmethod
    def _is_known_bcrp_debug_tail(
        value: str,
    ) -> bool:
        """
        Reconoce el HTML de diagnóstico que BCRP puede
        concatenar después de una respuesta JSON válida.

        No acepta contenido arbitrario posterior al JSON.
        """

        normalized = value.strip().casefold()

        if not normalized:
            return False

        return (
            normalized.startswith("<br")
            and "xdebug-error" in normalized
            and (
                "notice:" in normalized
                or "warning:" in normalized
                or "deprecated:" in normalized
            )
        )


    async def _request_json_with_retries(
        self,
        *,
        client: httpx.AsyncClient,
        url: str,
    ):
        for attempt in range(
            1,
            self.MAX_REQUEST_ATTEMPTS + 1,
        ):
            try:
                response = await client.get(url)
                response.raise_for_status()

                try:
                    return response.json()

                except ValueError as exc:
                    response_text = getattr(
                        response,
                        "text",
                        None,
                    )

                    if (
                        not isinstance(
                            response_text,
                            str,
                        )
                        or not response_text.strip()
                    ):
                        raise BCRPApiResponseError(
                            "BCRP respondió con contenido que "
                            "no es JSON válido. "
                            f"URL: {url}"
                        ) from exc

                    cleaned_text = (
                        response_text.lstrip()
                    )

                    try:
                        payload, end_position = (
                            json.JSONDecoder()
                            .raw_decode(
                                cleaned_text
                            )
                        )

                    except (
                        json.JSONDecodeError,
                        TypeError,
                    ) as decode_exc:
                        raise BCRPApiResponseError(
                            "BCRP respondió con contenido que "
                            "no es JSON válido. "
                            f"URL: {url}"
                        ) from decode_exc

                    trailing_content = (
                        cleaned_text[
                            end_position:
                        ].strip()
                    )

                    if not trailing_content:
                        return payload

                    if (
                        self
                        ._is_known_bcrp_debug_tail(
                            trailing_content
                        )
                    ):
                        return payload

                    raise BCRPApiResponseError(
                        "BCRP devolvió un JSON válido "
                        "seguido de contenido inesperado. "
                        f"URL: {url}"
                    ) from exc

            except BCRPApiResponseError:
                if (
                    attempt
                    < self.MAX_REQUEST_ATTEMPTS
                ):
                    await self._sleep_before_retry(
                        attempt
                    )
                    continue

                raise

            except httpx.HTTPStatusError as exc:
                status_code = (
                    exc.response.status_code
                )

                if (
                    status_code
                    in self.RETRYABLE_STATUS_CODES
                    and attempt
                    < self.MAX_REQUEST_ATTEMPTS
                ):
                    await self._sleep_before_retry(
                        attempt
                    )
                    continue

                raise BCRPRequestError(
                    "La API BCRP respondió "
                    f"HTTP {status_code}. "
                    "No fue posible completar "
                    "la consulta."
                ) from exc

            except httpx.TransportError as exc:
                if (
                    attempt
                    < self.MAX_REQUEST_ATTEMPTS
                ):
                    await self._sleep_before_retry(
                        attempt
                    )
                    continue

                raise BCRPRequestError(
                    "No fue posible consultar "
                    "la API BCRP después de "
                    f"{self.MAX_REQUEST_ATTEMPTS} "
                    "intentos: "
                    f"{exc}"
                ) from exc

        raise BCRPRequestError(
            "No fue posible completar "
            "la consulta a la API BCRP."
        )

    async def _request_text_with_retries(
        self,
        *,
        client: httpx.AsyncClient,
        url: str,
    ) -> str:
        """
        Descarga texto desde BCRP aplicando la misma
        política de reintentos utilizada por JSON.
        """

        for attempt in range(
            1,
            self.MAX_REQUEST_ATTEMPTS + 1,
        ):
            try:
                response = await client.get(
                    url
                )

                response.raise_for_status()

                return response.text

            except httpx.HTTPStatusError as exc:
                status_code = (
                    exc.response.status_code
                )

                if (
                    status_code
                    in self.RETRYABLE_STATUS_CODES
                    and attempt
                    < self.MAX_REQUEST_ATTEMPTS
                ):
                    await self._sleep_before_retry(
                        attempt
                    )
                    continue

                raise BCRPRequestError(
                    "La página de resultados BCRP "
                    "respondió HTTP "
                    f"{status_code}. "
                    "No fue posible completar "
                    "el fallback diario."
                ) from exc

            except httpx.TransportError as exc:
                if (
                    attempt
                    < self.MAX_REQUEST_ATTEMPTS
                ):
                    await self._sleep_before_retry(
                        attempt
                    )
                    continue

                raise BCRPRequestError(
                    "No fue posible consultar "
                    "la página de resultados "
                    "diarios BCRP después de "
                    f"{self.MAX_REQUEST_ATTEMPTS} "
                    f"intentos: {exc}"
                ) from exc

        raise BCRPRequestError(
            "No fue posible completar "
            "el fallback diario BCRP."
        )

    @classmethod
    def _is_valid_api_value(
        cls,
        raw_value: str | None,
    ) -> bool:
        """
        Determina si el valor recibido por JSON
        puede ser procesado normalmente por el
        aplanador.

        No modifica el valor.
        """

        if raw_value is None:
            return True

        cleaned = str(
            raw_value
        ).strip()

        if (
            cleaned.casefold()
            in {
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
        ):
            return True

        # Mantiene compatibilidad con el comportamiento
        # actual del flattener para valores como 3,75.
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

    async def _repair_daily_malformed_values(
        self,
        *,
        client: httpx.AsyncClient,
        batch: ParsedBatch,
    ) -> ParsedBatch:
        """
        Recupera valores diarios malformados mediante
        la página oficial de resultados de BCRPData.

        Nunca intenta interpretar artificialmente
        una cadena corrupta.
        """

        repaired_periods: list[
            BCRPApiPeriod
        ] = []

        for period in batch.periods:
            repaired_values = dict(
                period.values
            )

            try:
                target_date = (
                    BCRPTimeNormalizer
                    .normalize_daily(
                        period.period
                    )
                    .date
                )

            except BCRPParseError as exc:
                raise BCRPApiResponseError(
                    "No fue posible normalizar "
                    "el período diario "
                    f"{period.period!r} "
                    "para aplicar el "
                    "fallback BCRP."
                ) from exc

            for (
                code,
                raw_value,
            ) in period.values.items():

                # Valor normal o faltante:
                # no necesita fallback.
                if self._is_valid_api_value(
                    raw_value
                ):
                    continue

                fallback_url = (
                    BCRPDailyResultsParser
                    .build_url(
                        series_code=code,
                        target_date=target_date,
                    )
                )

                html = (
                    await self
                    ._request_text_with_retries(
                        client=client,
                        url=fallback_url,
                    )
                )

                try:
                    fallback_value = (
                        BCRPDailyResultsParser
                        .parse_value(
                            html,
                            target_date=target_date,
                        )
                    )

                except BCRPParseError as exc:
                    raise BCRPApiResponseError(
                        "BCRP devolvió un "
                        "valor diario malformado "
                        "y el fallback oficial "
                        "no permitió recuperar "
                        "un valor válido. "
                        f"Serie: {code}. "
                        f"Período: "
                        f"{period.period}. "
                        f"URL fallback: "
                        f"{fallback_url}"
                    ) from exc

                repaired_values[
                    code
                ] = fallback_value

            repaired_periods.append(
                BCRPApiPeriod(
                    period=period.period,
                    values=repaired_values,
                )
            )

        return ParsedBatch(
            codes=batch.codes,
            series=batch.series,
            periods=repaired_periods,
        )

    @classmethod
    def split_codes(
        cls,
        codes: list[str],
    ) -> list[list[str]]:
        cleaned = [
            code.strip().upper()
            for code in codes
            if code and code.strip()
        ]

        if not cleaned:
            raise BCRPApiError(
                "Debe proporcionarse al menos un código de serie."
            )

        # Elimina duplicados conservando el orden original.
        unique_codes = list(dict.fromkeys(cleaned))

        return [
            unique_codes[
                index:index + cls.MAX_SERIES_PER_REQUEST
            ]
            for index in range(
                0,
                len(unique_codes),
                cls.MAX_SERIES_PER_REQUEST,
            )
        ]

    @classmethod
    def build_url(
        cls,
        codes: list[str],
        start_period: str | None = None,
        end_period: str | None = None,
        language: str = "esp",
    ) -> str:
        if not codes:
            raise BCRPApiError(
                "Debe proporcionarse al menos un código."
            )

        if len(codes) > cls.MAX_SERIES_PER_REQUEST:
            raise BCRPApiError(
                "Una consulta individual BCRP no puede contener "
                "más de 10 series."
            )

        normalized_codes = [
            code.strip().upper()
            for code in codes
        ]

        if any(not code for code in normalized_codes):
            raise BCRPApiError(
                "Se encontró un código de serie vacío."
            )

        if language not in cls.VALID_LANGUAGES:
            raise BCRPApiError(
                "El idioma debe ser 'esp' o 'ing'."
            )

        if end_period is not None and start_period is None:
            raise BCRPApiError(
                "No puede indicarse periodo final sin periodo inicial."
            )

        codes_path = "-".join(normalized_codes)

        url = f"{cls.BASE_URL}/{codes_path}/json"

        if start_period is not None:
            url += f"/{start_period}"

        if end_period is not None:
            url += f"/{end_period}"

        if (
            start_period is not None
            and end_period is not None
        ):
            url += f"/{language}"

        return url

    @staticmethod
    def _repair_mojibake(
        value: str,
    ) -> str:
        """
        Repara texto UTF-8 que haya sido interpretado
        incorrectamente como Latin-1/ISO-8859-1.

        Ejemplo:

            CrÃ©ditos
                ↓
            Créditos

        BCRP puede exponer nombres HTML con este problema
        de codificación, mientras que la respuesta JSON de
        la API puede devolver el mismo nombre correctamente
        codificado.
        """

        repaired = value

        for _ in range(2):
            if not any(
                marker in repaired
                for marker in (
                    "Ã",
                    "Â",
                    "â",
                    "ð",
                )
            ):
                break

            try:
                candidate = (
                    repaired
                    .encode("latin-1")
                    .decode("utf-8")
                )

            except (
                UnicodeEncodeError,
                UnicodeDecodeError,
            ):
                break

            if candidate == repaired:
                break

            repaired = candidate

        return repaired

    @staticmethod
    def _normalize_name(
        value: str,
    ) -> str:
        """
        Normaliza nombres de series para comparación.

        Además de espacios y mayúsculas/minúsculas,
        corrige posibles problemas de codificación
        provenientes del HTML de BCRP.
        """

        repaired = (
            BCRPApiClient
            ._repair_mojibake(
                value
            )
        )

        return " ".join(
            repaired.split()
        ).casefold()

    @classmethod
    def _series_name_match_rank(
        cls,
        api_name: str,
        expected_name: str,
    ) -> int | None:
        """
        Determina la fuerza de coincidencia entre el nombre
        devuelto por BCRP y el nombre descubierto.

        Prioridad:
        0 = coincidencia exacta.
        1 = coincidencia como sufijo después de " - ".
        2 = coincidencia como frase completa dentro del nombre.
        """

        api_normalized = cls._normalize_name(
            api_name
        )

        expected_normalized = cls._normalize_name(
            expected_name
        )

        if api_normalized == expected_normalized:
            return 0

        if api_normalized.endswith(
            f" - {expected_normalized}"
        ):
            return 1

        padded_api = f" {api_normalized} "
        padded_expected = f" {expected_normalized} "

        if padded_expected in padded_api:
            return 2

        return None

    @classmethod
    def _validate_series_names(
        cls,
        requested_codes: list[str],
        series_names: dict[str, str],
    ) -> dict[str, str]:
        """
        Normaliza el mapa código -> nombre descubierto
        previamente en la página general.
        """

        normalized: dict[str, str] = {}

        for raw_code, raw_name in series_names.items():
            code = raw_code.strip().upper()

            if not code:
                continue

            if not isinstance(raw_name, str):
                raise BCRPApiError(
                    f"Nombre inválido para la serie {code}."
                )

            name = raw_name.strip()

            if not name:
                raise BCRPApiError(
                    f"Nombre vacío para la serie {code}."
                )

            normalized[code] = name

        missing = [
            code
            for code in requested_codes
            if code not in normalized
        ]

        if missing:
            raise BCRPApiError(
                "Faltan nombres de referencia para las series: "
                + ", ".join(missing)
            )

        return normalized

    async def fetch_many(
        self,
        codes: list[str],
        series_names: dict[str, str],
        start_period: str | None = None,
        end_period: str | None = None,
        language: str = "esp",
        frequency: str | None = None,
    ) -> BCRPApiResult:
        """
        Descarga cualquier cantidad de códigos.

        Además del límite oficial de 10 series, los rangos
        diarios extensos se dividen temporalmente para evitar
        respuestas HTTP demasiado grandes.
        """

        code_batches = self.split_codes(
            codes
        )

        requested_codes = [
            code
            for batch in code_batches
            for code in batch
        ]

        expected_names = (
            self._validate_series_names(
                requested_codes=requested_codes,
                series_names=series_names,
            )
        )

        period_ranges = (
            self.split_period_range(
                start_period=start_period,
                end_period=end_period,
                frequency=frequency,
            )
        )

        parsed_batches: list[
            ParsedBatch
        ] = []

        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 "
                    "(compatible; AutomatizadorCSV/0.1; "
                    "+BCRPData API client)"
                )
            },
        ) as client:
            for (
                range_start,
                range_end,
            ) in period_ranges:
                for batch_codes in code_batches:
                    url = self.build_url(
                        codes=batch_codes,
                        start_period=range_start,
                        end_period=range_end,
                        language=language,
                    )

                    payload = await (
                        self
                        ._request_json_with_retries(
                            client=client,
                            url=url,
                        )
                    )

                    batch_expected_names = {
                        code: expected_names[code]
                        for code in batch_codes
                    }

                    parsed_batch = self.parse_payload(
                        requested_codes=batch_codes,
                        expected_names=(
                            batch_expected_names
                        ),
                        payload=payload,
                    )

                    if (
                        isinstance(frequency, str)
                        and frequency.strip().casefold()
                        == "diaria"
                    ):
                        parsed_batch = (
                            await self
                            ._repair_daily_malformed_values(
                                client=client,
                                batch=parsed_batch,
                            )
                        )

                    parsed_batches.append(
                        parsed_batch
                    )

        return self.merge_batches(
            requested_codes=requested_codes,
            batches=parsed_batches,
            frequency=frequency,
        )

    @classmethod
    def parse_payload(
        cls,
        requested_codes: list[str],
        expected_names: dict[str, str],
        payload: dict,
    ) -> ParsedBatch:
        """
        Convierte la respuesta JSON de BCRP.

        IMPORTANTE:
        No supone que la API devuelva las series en el mismo
        orden en que fueron solicitadas.

        Primero identifica a qué código pertenece cada nombre
        devuelto por BCRP y recién después asigna los valores.
        """

        if not isinstance(payload, dict):
            raise BCRPApiResponseError(
                "La respuesta raíz de BCRP no es un objeto JSON."
            )

        config = payload.get("config")
        periods_payload = payload.get("periods")

        if not isinstance(config, dict):
            raise BCRPApiResponseError(
                "La respuesta BCRP no contiene 'config'."
            )

        series_payload = config.get("series")

        if not isinstance(series_payload, list):
            raise BCRPApiResponseError(
                "La respuesta BCRP no contiene "
                "'config.series'."
            )

        if not isinstance(periods_payload, list):
            raise BCRPApiResponseError(
                "La respuesta BCRP no contiene 'periods'."
            )

        if len(series_payload) != len(requested_codes):
            raise BCRPApiResponseError(
                "La cantidad de series devuelta por BCRP "
                "no coincide con la cantidad solicitada. "
                f"Solicitadas: {len(requested_codes)}. "
                f"Recibidas: {len(series_payload)}."
            )

        missing_expected_names = [
            code
            for code in requested_codes
            if code not in expected_names
        ]

        if missing_expected_names:
            raise BCRPApiResponseError(
                "Faltan nombres esperados para: "
                + ", ".join(missing_expected_names)
            )

        # Código correspondiente a cada posición de la
        # RESPUESTA REAL de la API.
        response_order_codes: list[str] = []

        series_by_code: dict[str, BCRPApiSeries] = {}

        for item in series_payload:
            if not isinstance(item, dict):
                raise BCRPApiResponseError(
                    "Se encontraron metadatos de serie "
                    "con estructura inválida."
                )

            api_name = item.get("name")

            if (
                not isinstance(api_name, str)
                or not api_name.strip()
            ):
                raise BCRPApiResponseError(
                    "La API devolvió una serie sin "
                    "nombre válido."
                )

            api_name = api_name.strip()

            ranked_matches: list[
                tuple[int, str]
            ] = []

            for code in requested_codes:
                rank = (
                    cls
                    ._series_name_match_rank(
                        api_name=api_name,
                        expected_name=(
                            expected_names[code]
                        ),
                    )
                )

                if rank is not None:
                    ranked_matches.append(
                        (
                            rank,
                            code,
                        )
                    )

            if not ranked_matches:
                raise BCRPApiResponseError(
                    "No fue posible relacionar la serie "
                    f"devuelta por BCRP '{api_name}' "
                    "con ninguno de los códigos solicitados."
                )

            best_rank = min(
                rank
                for rank, _code
                in ranked_matches
            )

            best_matches = [
                code
                for rank, code
                in ranked_matches
                if rank == best_rank
            ]

            if len(best_matches) > 1:
                raise BCRPApiResponseError(
                    "La serie devuelta por BCRP "
                    f"'{api_name}' coincide con más de un "
                    "código con la misma prioridad. "
                    "No se realizará una asociación "
                    "ambigua."
                )

            code = best_matches[0]

            if code in series_by_code:
                raise BCRPApiResponseError(
                    "BCRP devolvió más de una serie que "
                    f"corresponde al código {code}."
                )

            decimals_raw = item.get("dec")

            try:
                decimals = (
                    int(decimals_raw)
                    if decimals_raw is not None
                    else None
                )
            except (TypeError, ValueError):
                decimals = None

            response_order_codes.append(code)

            series_by_code[code] = BCRPApiSeries(
                code=code,
                name=api_name,
                decimals=decimals,
            )

        missing_series = [
            code
            for code in requested_codes
            if code not in series_by_code
        ]

        if missing_series:
            raise BCRPApiResponseError(
                "No fue posible identificar las series: "
                + ", ".join(missing_series)
            )

        periods: list[BCRPApiPeriod] = []

        for period_item in periods_payload:
            if not isinstance(period_item, dict):
                raise BCRPApiResponseError(
                    "Se encontró un período con "
                    "estructura inválida."
                )

            period_name = period_item.get("name")
            raw_values = period_item.get("values")

            if not isinstance(period_name, str):
                raise BCRPApiResponseError(
                    "Se encontró un período sin nombre válido."
                )

            if not isinstance(raw_values, list):
                raise BCRPApiResponseError(
                    f"El período {period_name} "
                    "no contiene 'values'."
                )

            if len(raw_values) != len(
                response_order_codes
            ):
                raise BCRPApiResponseError(
                    f"El período {period_name} devolvió "
                    f"{len(raw_values)} valores para "
                    f"{len(response_order_codes)} series."
                )

            values: dict[str, str | None] = {}

            # CLAVE DE LA CORRECCIÓN:
            # usamos el orden REAL que devolvió BCRP.
            for code, value in zip(
                response_order_codes,
                raw_values,
                strict=True,
            ):
                if value is None:
                    values[code] = None
                else:
                    values[code] = str(value).strip()

            # Reordenamos únicamente la representación final.
            ordered_values = {
                code: values[code]
                for code in requested_codes
            }

            periods.append(
                BCRPApiPeriod(
                    period=period_name.strip(),
                    values=ordered_values,
                )
            )

        # La salida vuelve al orden solicitado, pero la
        # asociación código/valor ya quedó determinada
        # usando el orden real de respuesta.
        ordered_series = [
            series_by_code[code]
            for code in requested_codes
        ]

        return ParsedBatch(
            codes=requested_codes,
            series=ordered_series,
            periods=periods,
        )

    @classmethod
    def merge_batches(
        cls,
        requested_codes: list[str],
        batches: list[ParsedBatch],
        frequency: str | None = None,
    ) -> BCRPApiResult:
        """
        Une respuestas 10 + N por período.

        Si una serie no dispone de un período presente en otro
        lote, su valor queda como None.

        Nunca inventa información.
        """

        if not batches:
            raise BCRPApiResponseError(
                "No existen lotes para consolidar."
            )

        series_by_code: dict[str, BCRPApiSeries] = {}

        periods_by_name: dict[
            str,
            dict[str, str | None],
        ] = {}

        for batch in batches:
            for serie in batch.series:
                series_by_code[serie.code] = serie

            for period in batch.periods:
                if period.period not in periods_by_name:
                    periods_by_name[period.period] = {}

                periods_by_name[period.period].update(
                    period.values
                )

        missing_series = [
            code
            for code in requested_codes
            if code not in series_by_code
        ]

        if missing_series:
            raise BCRPApiResponseError(
                "Faltan series después de consolidar "
                "los lotes: "
                + ", ".join(missing_series)
            )

        ordered_series = [
            series_by_code[code]
            for code in requested_codes
        ]

        period_items = list(
            periods_by_name.items()
        )

        if frequency is not None:
            period_items.sort(
                key=lambda item: (
                    BCRPTimeNormalizer
                    .normalize(
                        item[0],
                        frequency=frequency,
                    )
                    .date
                )
            )

        merged_periods: list[BCRPApiPeriod] = []

        for (
            period_name,
            available_values,
        ) in period_items:

            complete_values = {
                code: available_values.get(code)
                for code in requested_codes
            }

            merged_periods.append(
                BCRPApiPeriod(
                    period=period_name,
                    values=complete_values,
                )
            )

        return BCRPApiResult(
            requested_codes=requested_codes,
            batch_count=len(batches),
            series_count=len(ordered_series),
            period_count=len(merged_periods),
            series=ordered_series,
            periods=merged_periods,
        )
