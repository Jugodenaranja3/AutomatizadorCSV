from __future__ import annotations

from dataclasses import dataclass

from .analyzer import BCRPAnalyzer
from .api_client import BCRPApiClient
from .exceptions import BCRPError
from .flattener import BCRPFlattener
from .models import (
    BCRPApiResult,
    BCRPDataset,
    BCRPFlattenedDataset,
    BCRPSeries,
)
from .time_normalizer import BCRPTimeNormalizer


@dataclass
class BCRPMonthlyPipelineResult:
    dataset: BCRPDataset
    api_result: BCRPApiResult
    flattened: BCRPFlattenedDataset
    start_period: str
    end_period: str


class BCRPMonthlyPipeline:
    """
    Orquesta el flujo mensual completo:

    URL
      -> descubrimiento
      -> selección de series
      -> resolución del rango disponible
      -> validación del rango solicitado
      -> API
      -> batching
      -> consolidación
      -> aplanado
    """

    def __init__(self) -> None:
        self.analyzer = BCRPAnalyzer()
        self.api = BCRPApiClient()

    @staticmethod
    def _parse_api_period(
        period: str,
    ) -> tuple[int, int]:
        """
        Convierte un periodo YYYY-M a una tupla
        comparable.

        Ejemplo:

        2024-3 -> (2024, 3)
        """

        try:
            year_text, month_text = period.split(
                "-",
                maxsplit=1,
            )

            year = int(year_text)
            month = int(month_text)

        except (
            ValueError,
            AttributeError,
        ) as exc:
            raise BCRPError(
                f"Periodo inválido: {period}. "
                "El formato esperado es YYYY-M."
            ) from exc

        if year < 1:
            raise BCRPError(
                f"Año inválido: {period}."
            )

        if month < 1 or month > 12:
            raise BCRPError(
                f"Mes inválido: {period}. "
                "El mes debe estar entre 1 y 12."
            )

        return year, month

    @staticmethod
    def _select_series(
        dataset: BCRPDataset,
        series_codes: list[str] | None,
    ) -> list[BCRPSeries]:
        """
        Resuelve las series que realmente serán
        procesadas.

        series_codes=None:
            procesa todas las series.

        series_codes=[...]:
            procesa únicamente las seleccionadas.
        """

        if series_codes is None:
            return list(dataset.series)

        cleaned_codes = [
            code.strip()
            for code in series_codes
            if code.strip()
        ]

        if not cleaned_codes:
            raise BCRPError(
                "Debe seleccionar al menos "
                "una serie."
            )

        if len(cleaned_codes) != len(
            set(cleaned_codes)
        ):
            raise BCRPError(
                "La selección contiene "
                "códigos de serie duplicados."
            )

        available_by_code = {
            series.code: series
            for series in dataset.series
        }

        unknown_codes = [
            code
            for code in cleaned_codes
            if code not in available_by_code
        ]

        if unknown_codes:
            raise BCRPError(
                "Las siguientes series no "
                "pertenecen al recurso: "
                + ", ".join(unknown_codes)
            )

        return [
            available_by_code[code]
            for code in cleaned_codes
        ]

    @classmethod
    def _validate_requested_range(
        cls,
        *,
        start_period: str,
        end_period: str,
        available_start: str,
        available_end: str,
    ) -> None:
        requested_start = (
            cls._parse_api_period(
                start_period
            )
        )

        requested_end = (
            cls._parse_api_period(
                end_period
            )
        )

        minimum = cls._parse_api_period(
            available_start
        )

        maximum = cls._parse_api_period(
            available_end
        )

        if requested_start > requested_end:
            raise BCRPError(
                "El periodo inicial no puede "
                "ser posterior al periodo final."
            )

        if requested_start < minimum:
            raise BCRPError(
                "El periodo inicial "
                f"{start_period} está fuera "
                "del rango disponible. "
                "Este recurso comienza en "
                f"{available_start}."
            )

        if requested_start > maximum:
            raise BCRPError(
                "El periodo inicial "
                f"{start_period} está fuera "
                "del rango disponible. "
                "Este recurso termina en "
                f"{available_end}."
            )

        if requested_end < minimum:
            raise BCRPError(
                "El periodo final "
                f"{end_period} está fuera "
                "del rango disponible. "
                "Este recurso comienza en "
                f"{available_start}."
            )

        if requested_end > maximum:
            raise BCRPError(
                "El periodo final "
                f"{end_period} está fuera "
                "del rango disponible. "
                "Este recurso termina en "
                f"{available_end}."
            )

    @staticmethod
    def resolve_full_range(
        dataset: BCRPDataset,
    ) -> tuple[str, str]:
        """
        Calcula el rango global de las series
        contenidas en el dataset recibido.

        Esto es importante porque el dataset
        puede contener TODAS las series o
        solamente las seleccionadas.
        """

        if not dataset.series:
            raise BCRPError(
                "El dataset no contiene series."
            )

        if dataset.frequency != "mensual":
            raise BCRPError(
                "La resolución automática "
                "implementada actualmente "
                "corresponde a datasets "
                "mensuales."
            )

        starts = [
            BCRPTimeNormalizer.normalize_monthly(
                series.start_period
            )
            for series in dataset.series
        ]

        ends = [
            BCRPTimeNormalizer.normalize_monthly(
                series.end_period
            )
            for series in dataset.series
        ]

        earliest = min(
            starts,
            key=lambda item: item.date,
        )

        latest = max(
            ends,
            key=lambda item: item.date,
        )

        start_period = (
            f"{earliest.year}-"
            f"{earliest.month}"
        )

        end_period = (
            f"{latest.year}-"
            f"{latest.month}"
        )

        return start_period, end_period

    async def process(
        self,
        url: str,
        start_period: str | None = None,
        end_period: str | None = None,
        series_codes: list[str] | None = None,
    ) -> BCRPMonthlyPipelineResult:
        """
        Ejecuta el pipeline mensual completo.

        Permite:

        - todas las series;
        - un subconjunto de series;
        - rango automático;
        - rango personalizado.
        """

        original_dataset = (
            await self.analyzer.analyze(
                url
            )
        )

        if (
            original_dataset.frequency
            != "mensual"
        ):
            raise BCRPError(
                "Esta primera versión del "
                "pipeline solamente procesa "
                "datasets mensuales."
            )

        selected_series = (
            self._select_series(
                dataset=original_dataset,
                series_codes=series_codes,
            )
        )

        # A partir de este punto el pipeline
        # trabaja únicamente con las series
        # seleccionadas.
        dataset = (
            original_dataset.model_copy(
                update={
                    "series": selected_series,
                    "series_count": len(
                        selected_series
                    ),
                }
            )
        )

        (
            available_start,
            available_end,
        ) = self.resolve_full_range(
            dataset
        )

        # Sin fechas:
        # usar el rango completo de las series
        # seleccionadas.
        if (
            start_period is None
            and end_period is None
        ):
            start_period = available_start
            end_period = available_end

        elif (
            start_period is None
            or end_period is None
        ):
            raise BCRPError(
                "Debe indicar ambos períodos "
                "o dejar ambos vacíos."
            )

        else:
            self._validate_requested_range(
                start_period=start_period,
                end_period=end_period,
                available_start=available_start,
                available_end=available_end,
            )

        codes = [
            series.code
            for series in dataset.series
        ]

        series_names = {
            series.code: series.name
            for series in dataset.series
        }

        api_result = await self.api.fetch_many(
            codes=codes,
            series_names=series_names,
            start_period=start_period,
            end_period=end_period,
            language="esp",
        )

        flattened = (
            BCRPFlattener.flatten_monthly(
                api_result
            )
        )

        return BCRPMonthlyPipelineResult(
            dataset=dataset,
            api_result=api_result,
            flattened=flattened,
            start_period=start_period,
            end_period=end_period,
        )