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
from .time_normalizer import (
    BCRPTimeNormalizer,
)


@dataclass
class BCRPPipelineResult:
    dataset: BCRPDataset
    api_result: BCRPApiResult
    flattened: BCRPFlattenedDataset
    start_period: str
    end_period: str


# Compatibilidad con imports existentes.
BCRPMonthlyPipelineResult = (
    BCRPPipelineResult
)


class BCRPPipeline:
    """
    Pipeline principal BCRP.

    Frecuencias validadas actualmente:

    - mensual;
    - anual.

    Flujo:

    URL
      ↓
    Analyzer
      ↓
    selección de series
      ↓
    rango disponible
      ↓
    validación de rango
      ↓
    BCRP API
      ↓
    batching
      ↓
    consolidación
      ↓
    aplanado
    """

    SUPPORTED_FREQUENCIES = {
        "diaria",
        "mensual",
        "trimestral",
        "anual",
    }

    def __init__(self) -> None:
        self.analyzer = (
            BCRPAnalyzer()
        )

        self.api = (
            BCRPApiClient()
        )

    @staticmethod
    def _parse_api_period(
        period: str,
    ) -> tuple[int, int]:
        """
        Compatibilidad con la lógica
        mensual anterior.

        2024-3
            ↓
        (2024, 3)
        """

        return (
            BCRPPipeline
            ._parse_period_key(
                period,
                frequency="mensual",
            )
        )

    @staticmethod
    def _parse_period_key(
        period: str,
        *,
        frequency: str,
    ) -> tuple[int, ...]:
        """
        Convierte un periodo API
        en una clave comparable.

        Diaria:
            02-01-2024
            ↓
            (2024, 1, 2)

        Mensual:
            2024-3
            ↓
            (2024, 3)

        Trimestral:
            2024-2
            ↓
            (2024, 2)

        Anual:
            2024
            ↓
            (2024, 0)
        """

        normalized_frequency = (
            frequency
            .strip()
            .casefold()
        )

        if normalized_frequency == "diaria":
            normalized = (
                BCRPTimeNormalizer
                .normalize_daily(
                    period
                )
            )

            return (
                normalized.year,
                normalized.month,
                normalized.date.day,
            )

        if normalized_frequency == "mensual":
            try:
                (
                    year_text,
                    month_text,
                ) = period.split(
                    "-",
                    maxsplit=1,
                )

                year = int(
                    year_text
                )

                month = int(
                    month_text
                )

            except (
                ValueError,
                AttributeError,
            ) as exc:
                raise BCRPError(
                    f"Periodo inválido: "
                    f"{period}. "
                    "El formato esperado "
                    "es YYYY-M."
                ) from exc

            if year < 1:
                raise BCRPError(
                    f"Año inválido: "
                    f"{period}."
                )

            if (
                month < 1
                or month > 12
            ):
                raise BCRPError(
                    f"Mes inválido: "
                    f"{period}. "
                    "El mes debe estar "
                    "entre 1 y 12."
                )

            return (
                year,
                month,
            )

        if (
            normalized_frequency
            == "trimestral"
        ):
            try:
                (
                    year_text,
                    quarter_text,
                ) = period.split(
                    "-",
                    maxsplit=1,
                )

                year = int(
                    year_text
                )

                quarter = int(
                    quarter_text
                )

            except (
                ValueError,
                AttributeError,
            ) as exc:
                raise BCRPError(
                    "Periodo trimestral "
                    f"inválido: {period}. "
                    "El formato esperado "
                    "es YYYY-Q."
                ) from exc

            if year < 1:
                raise BCRPError(
                    f"Año inválido: "
                    f"{period}."
                )

            if (
                quarter < 1
                or quarter > 4
            ):
                raise BCRPError(
                    "Trimestre inválido: "
                    f"{period}. "
                    "Debe estar entre "
                    "1 y 4."
                )

            return (
                year,
                quarter,
            )

        if normalized_frequency == "anual":
            value = period.strip()

            if (
                len(value) != 4
                or not value.isdigit()
            ):
                raise BCRPError(
                    "Periodo anual inválido: "
                    f"{period}. "
                    "El formato esperado "
                    "es YYYY."
                )

            year = int(
                value
            )

            if year < 1:
                raise BCRPError(
                    f"Año inválido: "
                    f"{period}."
                )

            return (
                year,
                0,
            )

        raise BCRPError(
            "El pipeline no soporta "
            "la frecuencia: "
            f"{frequency}."
        )

    @staticmethod
    def _select_series(
        dataset: BCRPDataset,
        series_codes: (
            list[str] | None
        ),
    ) -> list[BCRPSeries]:
        """
        series_codes=None:

            procesa todas.

        series_codes=[...]:

            procesa únicamente
            las seleccionadas.
        """

        if series_codes is None:
            return list(
                dataset.series
            )

        cleaned_codes = [
            code.strip()
            for code in series_codes
            if code.strip()
        ]

        if not cleaned_codes:
            raise BCRPError(
                "Debe seleccionar "
                "al menos una serie."
            )

        if len(
            cleaned_codes
        ) != len(
            set(
                cleaned_codes
            )
        ):
            raise BCRPError(
                "La selección contiene "
                "códigos de serie "
                "duplicados."
            )

        available_by_code = {
            series.code: series
            for series
            in dataset.series
        }

        unknown_codes = [
            code
            for code
            in cleaned_codes
            if (
                code
                not in available_by_code
            )
        ]

        if unknown_codes:
            raise BCRPError(
                "Las siguientes series "
                "no pertenecen al recurso: "
                + ", ".join(
                    unknown_codes
                )
            )

        return [
            available_by_code[
                code
            ]
            for code
            in cleaned_codes
        ]

    @classmethod
    def _validate_requested_range(
        cls,
        *,
        start_period: str,
        end_period: str,
        available_start: str,
        available_end: str,
        frequency: (
            str | None
        ) = None,
    ) -> None:
        """
        Valida rangos mensuales
        y anuales.

        frequency es opcional para
        conservar compatibilidad con
        llamadas mensuales anteriores.
        """

        resolved_frequency = (
            frequency
        )

        if resolved_frequency is None:
            if (
                available_start.count("-")
                == 2
            ):
                resolved_frequency = "diaria"

            elif "-" in available_start:
                # YYYY-N es ambiguo entre
                # mensual y trimestral.
                #
                # Se conserva mensual como
                # compatibilidad histórica.
                # Los flujos nuevos siempre
                # envían frequency explícitamente.
                resolved_frequency = "mensual"

            else:
                resolved_frequency = "anual"

        requested_start = (
            cls._parse_period_key(
                start_period,
                frequency=(
                    resolved_frequency
                ),
            )
        )

        requested_end = (
            cls._parse_period_key(
                end_period,
                frequency=(
                    resolved_frequency
                ),
            )
        )

        minimum = (
            cls._parse_period_key(
                available_start,
                frequency=(
                    resolved_frequency
                ),
            )
        )

        maximum = (
            cls._parse_period_key(
                available_end,
                frequency=(
                    resolved_frequency
                ),
            )
        )

        if (
            requested_start
            > requested_end
        ):
            raise BCRPError(
                "El periodo inicial "
                "no puede ser posterior "
                "al periodo final."
            )

        if (
            requested_start
            < minimum
        ):
            raise BCRPError(
                "El periodo inicial "
                f"{start_period} "
                "está fuera del rango "
                "disponible. "
                "Este recurso comienza "
                f"en {available_start}."
            )

        if (
            requested_start
            > maximum
        ):
            raise BCRPError(
                "El periodo inicial "
                f"{start_period} "
                "está fuera del rango "
                "disponible. "
                "Este recurso termina "
                f"en {available_end}."
            )

        if (
            requested_end
            < minimum
        ):
            raise BCRPError(
                "El periodo final "
                f"{end_period} "
                "está fuera del rango "
                "disponible. "
                "Este recurso comienza "
                f"en {available_start}."
            )

        if (
            requested_end
            > maximum
        ):
            raise BCRPError(
                "El periodo final "
                f"{end_period} "
                "está fuera del rango "
                "disponible. "
                "Este recurso termina "
                f"en {available_end}."
            )

    @staticmethod
    def resolve_full_range(
        dataset: BCRPDataset,
    ) -> tuple[str, str]:
        """
        Calcula el rango global de
        las series actualmente
        seleccionadas.

        Mensual:

        May-2005 ... Ago-2026
            ↓
        2005-5 ... 2026-8

        Anual:

        1926 ... 2025
            ↓
        1926 ... 2025
        """

        if not dataset.series:
            raise BCRPError(
                "El dataset no "
                "contiene series."
            )

        frequency = (
            dataset.frequency
            .strip()
            .casefold()
        )

        if (
            frequency
            not in (
                BCRPPipeline
                .SUPPORTED_FREQUENCIES
            )
        ):
            raise BCRPError(
                "La resolución automática "
                "todavía no soporta "
                "la frecuencia: "
                f"{dataset.frequency}."
            )

        starts = [
            BCRPTimeNormalizer
            .normalize(
                series.start_period,
                frequency=frequency,
            )
            for series
            in dataset.series
        ]

        ends = [
            BCRPTimeNormalizer
            .normalize(
                series.end_period,
                frequency=frequency,
            )
            for series
            in dataset.series
        ]

        earliest = min(
            starts,
            key=lambda item: (
                item.date
            ),
        )

        latest = max(
            ends,
            key=lambda item: (
                item.date
            ),
        )

        start_period = (
            BCRPTimeNormalizer
            .to_api_period(
                earliest.original,
                frequency=frequency,
            )
        )

        end_period = (
            BCRPTimeNormalizer
            .to_api_period(
                latest.original,
                frequency=frequency,
            )
        )

        return (
            start_period,
            end_period,
        )

    async def process(
        self,
        url: str,
        start_period: (
            str | None
        ) = None,
        end_period: (
            str | None
        ) = None,
        series_codes: (
            list[str] | None
        ) = None,
    ) -> BCRPPipelineResult:
        """
        Ejecuta el pipeline completo.

        Actualmente:

        mensual ✅
        anual   ✅
        """

        original_dataset = (
            await self
            .analyzer
            .analyze(
                url
            )
        )

        frequency = (
            original_dataset
            .frequency
            .strip()
            .casefold()
        )

        if (
            frequency
            not in (
                self
                .SUPPORTED_FREQUENCIES
            )
        ):
            raise BCRPError(
                "El pipeline todavía "
                "no soporta "
                "la frecuencia: "
                f"{original_dataset.frequency}."
            )

        selected_series = (
            self._select_series(
                dataset=(
                    original_dataset
                ),
                series_codes=(
                    series_codes
                ),
            )
        )

        dataset = (
            original_dataset
            .model_copy(
                update={
                    "series": (
                        selected_series
                    ),
                    "series_count": len(
                        selected_series
                    ),
                }
            )
        )

        (
            available_start,
            available_end,
        ) = (
            self.resolve_full_range(
                dataset
            )
        )

        if (
            start_period is None
            and end_period is None
        ):
            start_period = (
                available_start
            )

            end_period = (
                available_end
            )

        elif (
            start_period is None
            or end_period is None
        ):
            raise BCRPError(
                "Debe indicar ambos "
                "períodos o dejar "
                "ambos vacíos."
            )

        else:
            self._validate_requested_range(
                start_period=(
                    start_period
                ),
                end_period=(
                    end_period
                ),
                available_start=(
                    available_start
                ),
                available_end=(
                    available_end
                ),
                frequency=(
                    frequency
                ),
            )

        codes = [
            series.code
            for series
            in dataset.series
        ]

        series_names = {
            series.code: series.name
            for series
            in dataset.series
        }

        api_result = (
            await self
            .api
            .fetch_many(
                codes=codes,
                series_names=(
                    series_names
                ),
                start_period=(
                    start_period
                ),
                end_period=(
                    end_period
                ),
                language="esp",
                frequency=(
                    frequency
                ),
            )
        )

        flattened = (
            BCRPFlattener
            .flatten(
                api_result,
                frequency=(
                    frequency
                ),
                dataset_title=(
                    dataset
                    .dataset_name
                ),
            )
        )

        return (
            BCRPPipelineResult(
                dataset=dataset,
                api_result=(
                    api_result
                ),
                flattened=(
                    flattened
                ),
                start_period=(
                    start_period
                ),
                end_period=(
                    end_period
                ),
            )
        )


# Compatibilidad temporal.
#
# FastAPI, export_cli y pruebas antiguas
# pueden seguir utilizando este nombre.
#
# Internamente ya es el mismo pipeline
# genérico.
BCRPMonthlyPipeline = (
    BCRPPipeline
)