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
      -> resolución automática del rango
      -> API
      -> batching
      -> consolidación
      -> aplanado
    """

    def __init__(self) -> None:
        self.analyzer = BCRPAnalyzer()
        self.api = BCRPApiClient()

    @staticmethod
    def resolve_full_range(
        dataset: BCRPDataset,
    ) -> tuple[str, str]:
        """
        Calcula el rango global del dataset utilizando:

        inicio = período inicial más antiguo
        fin    = período final más reciente

        Devuelve el formato requerido por la API:

        YYYY-M
        """

        if not dataset.series:
            raise BCRPError(
                "El dataset no contiene series."
            )

        if dataset.frequency != "mensual":
            raise BCRPError(
                "La resolución automática implementada "
                "actualmente corresponde a datasets mensuales."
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
            f"{earliest.year}-{earliest.month}"
        )

        end_period = (
            f"{latest.year}-{latest.month}"
        )

        return start_period, end_period

    async def process(
        self,
        url: str,
        start_period: str | None = None,
        end_period: str | None = None,
    ) -> BCRPMonthlyPipelineResult:
        dataset = await self.analyzer.analyze(url)

        if dataset.frequency != "mensual":
            raise BCRPError(
                "Esta primera versión del pipeline "
                "solamente procesa datasets mensuales."
            )

        if (
            start_period is None
            and end_period is None
        ):
            (
                start_period,
                end_period,
            ) = self.resolve_full_range(dataset)

        elif (
            start_period is None
            or end_period is None
        ):
            raise BCRPError(
                "Debe indicar ambos períodos o ninguno."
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
