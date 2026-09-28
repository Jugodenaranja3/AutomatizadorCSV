from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from .discovery import (
    SBSResourceDiscovery,
)
from .downloader import (
    SBSResourceDownloader,
)
from .exceptions import (
    SBSPipelineError,
)
from .family_registry import (
    SBSFamilyRegistry,
)
from .models import (
    SBSDiscoveryResult,
    SBSFlattenedDataset,
    SBSMeasureFlattenedDataset,
    SBSMeasureTableReport,
    SBSPeriodResource,
    SBSReport,
)


SBSReportType = (
    SBSReport
    | SBSMeasureTableReport
)

SBSFlattenedType = (
    SBSFlattenedDataset
    | SBSMeasureFlattenedDataset
)


@dataclass(frozen=True)
class SBSPipelineResult:
    """
    Resultado consolidado de una ejecución
    del pipeline mensual SBS.

    Puede contener cualquiera de las
    familias SBS registradas, siempre que
    expongan las propiedades comunes:

        report_date
        report_code
        observation_count
    """

    discovery: SBSDiscoveryResult

    resources: list[
        SBSPeriodResource
    ]

    reports: list[
        SBSReportType
    ]

    flattened: SBSFlattenedType

    start_period: str
    end_period: str

    missing_periods: list[str]

    @property
    def resource_count(self) -> int:
        return len(
            self.resources
        )

    @property
    def report_count(self) -> int:
        return len(
            self.reports
        )

    @property
    def observation_count(self) -> int:
        return sum(
            report.observation_count
            for report
            in self.reports
        )


class SBSPipeline:
    """
    Pipeline mensual principal SBS.

    Flujo:

        URL estadística SBS
              ↓
        discovery oficial
              ↓
        validación del rango
              ↓
        selección de recursos
        realmente publicados
              ↓
        identificación de meses
        no publicados
              ↓
        resolución de familia
              ↓
        descarga XLS
              ↓
        parser de familia
              ↓
        validación periodo recurso
        vs fecha interna
              ↓
        flattener de familia
              ↓
        dataset long-format

    El pipeline no conoce internamente
    las reglas estructurales de C-1216,
    B-2311 ni de futuras familias.

    Esa decisión se centraliza en
    SBSFamilyRegistry.

    Un mes no publicado por SBS no se
    convierte en un valor vacío ni en un
    archivo hipotético.

    Se registra explícitamente dentro de:

        missing_periods
    """

    def __init__(
        self,
        *,
        discovery=None,
        downloader=None,
        parser=None,
        flattener=None,
        family_registry=None,
    ) -> None:
        self.discovery = (
            discovery
            if discovery is not None
            else SBSResourceDiscovery()
        )

        self.downloader = (
            downloader
            if downloader is not None
            else SBSResourceDownloader()
        )

        # Overrides conservados para pruebas,
        # extensibilidad e inyección de
        # dependencias.
        #
        # Si son None, se utilizan los
        # componentes de la familia
        # registrada.
        self.parser = parser
        self.flattener = flattener

        self.family_registry = (
            family_registry
            if family_registry is not None
            else SBSFamilyRegistry
        )

    def _resolve_processing_components(
        self,
        *,
        report_code: str,
    ):
        handler = (
            self.family_registry
            .resolve(
                report_code
            )
        )

        parser = (
            self.parser
            if self.parser is not None
            else handler.parser
        )

        flattener = (
            self.flattener
            if self.flattener is not None
            else handler.flattener
        )

        return (
            handler,
            parser,
            flattener,
        )

    @staticmethod
    def _parse_period(
        period: str,
    ) -> tuple[int, int]:
        if not isinstance(
            period,
            str,
        ):
            raise SBSPipelineError(
                "El periodo SBS debe "
                "ser texto con formato "
                "YYYY-M o YYYY-MM."
            )

        value = period.strip()

        try:
            (
                year_text,
                month_text,
            ) = value.split(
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
            raise SBSPipelineError(
                "Periodo SBS inválido: "
                f"{period}. "
                "El formato esperado es "
                "YYYY-M o YYYY-MM."
            ) from exc

        if (
            len(year_text) != 4
            or year < 1900
        ):
            raise SBSPipelineError(
                "Año SBS inválido: "
                f"{period}."
            )

        if (
            month < 1
            or month > 12
        ):
            raise SBSPipelineError(
                "Mes SBS inválido: "
                f"{period}. "
                "Debe estar entre "
                "1 y 12."
            )

        return (
            year,
            month,
        )

    @classmethod
    def _normalize_period(
        cls,
        period: str,
    ) -> str:
        (
            year,
            month,
        ) = cls._parse_period(
            period
        )

        return (
            f"{year}-"
            f"{month:02d}"
        )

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
            cls._parse_period(
                start_period
            )
        )

        requested_end = (
            cls._parse_period(
                end_period
            )
        )

        minimum = (
            cls._parse_period(
                available_start
            )
        )

        maximum = (
            cls._parse_period(
                available_end
            )
        )

        if (
            requested_start
            > requested_end
        ):
            raise SBSPipelineError(
                "El periodo inicial "
                "no puede ser posterior "
                "al periodo final."
            )

        if requested_start < minimum:
            raise SBSPipelineError(
                "El periodo inicial "
                f"{start_period} "
                "está fuera del rango "
                "disponible. "
                "Este reporte comienza "
                f"en {available_start}."
            )

        if requested_start > maximum:
            raise SBSPipelineError(
                "El periodo inicial "
                f"{start_period} "
                "está fuera del rango "
                "disponible. "
                "Este reporte termina "
                f"en {available_end}."
            )

        if requested_end < minimum:
            raise SBSPipelineError(
                "El periodo final "
                f"{end_period} "
                "está fuera del rango "
                "disponible. "
                "Este reporte comienza "
                f"en {available_start}."
            )

        if requested_end > maximum:
            raise SBSPipelineError(
                "El periodo final "
                f"{end_period} "
                "está fuera del rango "
                "disponible. "
                "Este reporte termina "
                f"en {available_end}."
            )

    @classmethod
    def _enumerate_periods(
        cls,
        *,
        start_period: str,
        end_period: str,
    ) -> list[str]:
        (
            start_year,
            start_month,
        ) = cls._parse_period(
            start_period
        )

        (
            end_year,
            end_month,
        ) = cls._parse_period(
            end_period
        )

        if (
            (
                start_year,
                start_month,
            )
            >
            (
                end_year,
                end_month,
            )
        ):
            raise SBSPipelineError(
                "El periodo inicial "
                "no puede ser posterior "
                "al periodo final."
            )

        periods: list[str] = []

        year = start_year
        month = start_month

        while (
            (
                year,
                month,
            )
            <=
            (
                end_year,
                end_month,
            )
        ):
            periods.append(
                f"{year}-"
                f"{month:02d}"
            )

            month += 1

            if month == 13:
                month = 1
                year += 1

        return periods

    @classmethod
    def _select_resources(
        cls,
        *,
        discovery: SBSDiscoveryResult,
        start_period: str,
        end_period: str,
    ) -> tuple[
        list[SBSPeriodResource],
        list[str],
    ]:
        expected_periods = (
            cls._enumerate_periods(
                start_period=(
                    start_period
                ),
                end_period=(
                    end_period
                ),
            )
        )

        by_period: dict[
            str,
            SBSPeriodResource,
        ] = {}

        for resource in (
            discovery.resources
        ):
            period = (
                resource.period
            )

            if period in by_period:
                raise SBSPipelineError(
                    "SBS publicó más de un "
                    "recurso para el mismo "
                    "periodo y el pipeline "
                    "no puede decidir cuál "
                    "utilizar automáticamente: "
                    f"{period}."
                )

            by_period[
                period
            ] = resource

        resources = [
            by_period[period]
            for period
            in expected_periods
            if period in by_period
        ]

        missing_periods = [
            period
            for period
            in expected_periods
            if period not in by_period
        ]

        if not resources:
            raise SBSPipelineError(
                "No existen recursos SBS "
                "publicados dentro del "
                "rango solicitado "
                f"{start_period} a "
                f"{end_period}."
            )

        return (
            resources,
            missing_periods,
        )

    @staticmethod
    def _validate_report_resource(
        *,
        resource: SBSPeriodResource,
        report: SBSReportType,
    ) -> None:
        if (
            report.report_date.year
            != resource.year
            or
            report.report_date.month
            != resource.month
        ):
            raise SBSPipelineError(
                "La fecha interna del XLS "
                "no coincide con el periodo "
                "del recurso SBS. "
                f"Recurso: {resource.period}. "
                "Fecha interna: "
                f"{report.report_date}."
            )

        if (
            report.report_code
            is not None
            and
            report.report_code
            != resource.report_code
        ):
            raise SBSPipelineError(
                "El código detectado dentro "
                "del archivo SBS no coincide "
                "con el recurso solicitado. "
                f"Esperado: "
                f"{resource.report_code}. "
                f"Detectado: "
                f"{report.report_code}."
            )

    async def _process_resources(
        self,
        *,
        resources: list[
            SBSPeriodResource
        ],
        download_dir: str | Path,
        overwrite: bool,
        parser,
    ) -> list[
        SBSReportType
    ]:
        reports: list[
            SBSReportType
        ] = []

        for resource in resources:
            downloaded_path = (
                await self
                .downloader
                .download(
                    resource,
                    download_dir,
                    overwrite=(
                        overwrite
                    ),
                )
            )

            report = (
                parser.parse(
                    downloaded_path
                )
            )

            self._validate_report_resource(
                resource=resource,
                report=report,
            )

            reports.append(
                report
            )

        return reports

    async def process(
        self,
        source_url: str,
        *,
        start_period: str | None,
        end_period: str | None,
        download_dir: (
            str
            | Path
            | None
        ) = None,
        overwrite: bool = False,
    ) -> SBSPipelineResult:
        if (
            start_period is None
            or end_period is None
        ):
            raise SBSPipelineError(
                "SBS requiere indicar "
                "start_period y end_period "
                "explícitamente."
            )

        normalized_start = (
            self._normalize_period(
                start_period
            )
        )

        normalized_end = (
            self._normalize_period(
                end_period
            )
        )

        discovery = (
            await self
            .discovery
            .discover(
                source_url
            )
        )

        available_start = (
            discovery.start_period
        )

        available_end = (
            discovery.end_period
        )

        if (
            available_start is None
            or available_end is None
        ):
            raise SBSPipelineError(
                "El discovery SBS no "
                "contiene recursos "
                "disponibles."
            )

        self._validate_requested_range(
            start_period=(
                normalized_start
            ),
            end_period=(
                normalized_end
            ),
            available_start=(
                available_start
            ),
            available_end=(
                available_end
            ),
        )

        (
            resources,
            missing_periods,
        ) = self._select_resources(
            discovery=discovery,
            start_period=(
                normalized_start
            ),
            end_period=(
                normalized_end
            ),
        )

        (
            _,
            parser,
            flattener,
        ) = (
            self
            ._resolve_processing_components(
                report_code=(
                    discovery.report_code
                )
            )
        )

        if download_dir is None:
            with TemporaryDirectory() as (
                temporary_directory
            ):
                reports = (
                    await self
                    ._process_resources(
                        resources=resources,
                        download_dir=(
                            temporary_directory
                        ),
                        overwrite=False,
                        parser=parser,
                    )
                )

        else:
            reports = (
                await self
                ._process_resources(
                    resources=resources,
                    download_dir=(
                        download_dir
                    ),
                    overwrite=(
                        overwrite
                    ),
                    parser=parser,
                )
            )

        flattened = (
            flattener
            .flatten(
                reports=reports,
                resources=resources,
                source_url=source_url,
            )
        )

        return SBSPipelineResult(
            discovery=discovery,
            resources=resources,
            reports=reports,
            flattened=flattened,
            start_period=(
                normalized_start
            ),
            end_period=(
                normalized_end
            ),
            missing_periods=(
                missing_periods
            ),
        )