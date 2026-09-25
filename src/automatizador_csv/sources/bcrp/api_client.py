from __future__ import annotations

from dataclasses import dataclass

import httpx

from .exceptions import (
    BCRPApiError,
    BCRPApiResponseError,
    BCRPRequestError,
)
from .models import (
    BCRPApiPeriod,
    BCRPApiResult,
    BCRPApiSeries,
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

    VALID_LANGUAGES = {"esp", "ing"}

    def __init__(self, timeout_seconds: float = 30.0) -> None:
        self.timeout_seconds = timeout_seconds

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
    def _normalize_name(value: str) -> str:
        """
        Normaliza espacios y mayúsculas/minúsculas para
        comparar nombres sin alterar el contenido original.
        """
        return " ".join(
            value.split()
        ).casefold()

    @classmethod
    def _series_name_matches(
        cls,
        api_name: str,
        expected_name: str,
    ) -> bool:
        """
        La página general normalmente contiene:

        IPC Subyacente

        mientras que la API puede devolver:

        Índice de precios ... - IPC Subyacente

        Por eso aceptamos coincidencia exacta o coincidencia
        del nombre esperado como último nivel después de " - ".
        """

        api_normalized = cls._normalize_name(api_name)
        expected_normalized = cls._normalize_name(
            expected_name
        )

        if api_normalized == expected_normalized:
            return True

        return api_normalized.endswith(
            f" - {expected_normalized}"
        )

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
    ) -> BCRPApiResult:
        """
        Descarga cualquier cantidad de códigos.

        Si existen más de 10:
        - divide automáticamente las consultas;
        - detecta el orden REAL devuelto por BCRP;
        - asocia cada valor con su código correcto;
        - consolida todos los lotes.
        """

        batches = self.split_codes(codes)

        requested_codes = [
            code
            for batch in batches
            for code in batch
        ]

        expected_names = self._validate_series_names(
            requested_codes=requested_codes,
            series_names=series_names,
        )

        parsed_batches: list[ParsedBatch] = []

        try:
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
                for batch_codes in batches:
                    url = self.build_url(
                        codes=batch_codes,
                        start_period=start_period,
                        end_period=end_period,
                        language=language,
                    )

                    response = await client.get(url)
                    response.raise_for_status()

                    try:
                        payload = response.json()

                    except ValueError as exc:
                        raise BCRPApiResponseError(
                            "BCRP respondió con contenido que "
                            "no es JSON válido. "
                            f"URL: {url}"
                        ) from exc

                    batch_expected_names = {
                        code: expected_names[code]
                        for code in batch_codes
                    }

                    parsed = self.parse_payload(
                        requested_codes=batch_codes,
                        expected_names=batch_expected_names,
                        payload=payload,
                    )

                    parsed_batches.append(parsed)

        except BCRPApiResponseError:
            raise

        except httpx.HTTPError as exc:
            raise BCRPRequestError(
                f"No fue posible consultar la API BCRP: {exc}"
            ) from exc

        return self.merge_batches(
            requested_codes=requested_codes,
            batches=parsed_batches,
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

            matches = [
                code
                for code in requested_codes
                if cls._series_name_matches(
                    api_name=api_name,
                    expected_name=expected_names[code],
                )
            ]

            if not matches:
                raise BCRPApiResponseError(
                    "No fue posible relacionar la serie "
                    f"devuelta por BCRP '{api_name}' "
                    "con ninguno de los códigos solicitados."
                )

            if len(matches) > 1:
                raise BCRPApiResponseError(
                    "La serie devuelta por BCRP "
                    f"'{api_name}' coincide con más de un "
                    "código. No se realizará una asociación "
                    "ambigua."
                )

            code = matches[0]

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

        merged_periods: list[BCRPApiPeriod] = []

        for (
            period_name,
            available_values,
        ) in periods_by_name.items():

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
