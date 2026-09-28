from __future__ import annotations

from .exceptions import (
    SBSParseError,
)
from .models import (
    SBSMeasureFlattenedDataset,
    SBSMeasureFlattenedRow,
    SBSMeasureTableReport,
    SBSPeriodResource,
)


class SBSMeasureTableFlattener:
    """
    Consolida uno o varios reportes SBS
    de la familia:

        jerarquía × medidas

    en un único dataset long-format.

    Primera estructura validada:

        B-2311

    No modifica ni reemplaza
    SBSFlattener, utilizado por
    la familia sector × entidad.
    """

    SOURCE = "SBS"
    FREQUENCY = "mensual"

    @classmethod
    def flatten(
        cls,
        *,
        reports: list[
            SBSMeasureTableReport
        ],
        resources: list[
            SBSPeriodResource
        ],
        source_url: str,
    ) -> SBSMeasureFlattenedDataset:
        if not reports:
            raise SBSParseError(
                "No existen reportes SBS "
                "de medidas para aplanar."
            )

        if not resources:
            raise SBSParseError(
                "No existen recursos SBS "
                "de medidas para aplanar."
            )

        clean_source_url = (
            str(source_url)
            .strip()
        )

        if not clean_source_url:
            raise SBSParseError(
                "La URL fuente SBS "
                "está vacía."
            )

        resources_by_period = (
            cls._index_resources(
                resources
            )
        )

        reports_by_period = (
            cls._index_reports(
                reports
            )
        )

        resource_periods = set(
            resources_by_period
        )

        report_periods = set(
            reports_by_period
        )

        if (
            resource_periods
            != report_periods
        ):
            missing_reports = sorted(
                resource_periods
                - report_periods
            )

            missing_resources = sorted(
                report_periods
                - resource_periods
            )

            details: list[str] = []

            if missing_reports:
                details.append(
                    "sin reporte: "
                    + ", ".join(
                        missing_reports
                    )
                )

            if missing_resources:
                details.append(
                    "sin recurso: "
                    + ", ".join(
                        missing_resources
                    )
                )

            raise SBSParseError(
                "Los reportes SBS de "
                "medidas y sus recursos "
                "no corresponden a los "
                "mismos periodos"
                + (
                    ": "
                    + "; ".join(
                        details
                    )
                    if details
                    else "."
                )
            )

        ordered_periods = sorted(
            resource_periods,
            key=cls._period_key,
        )

        first_resource = (
            resources_by_period[
                ordered_periods[0]
            ]
        )

        report_code = (
            first_resource
            .report_code
        )

        cls._validate_report_codes(
            resources=resources,
            reports=reports,
            expected_code=report_code,
        )

        first_report = (
            reports_by_period[
                ordered_periods[0]
            ]
        )

        title = (
            first_report.title
            .strip()
        )

        if not title:
            raise SBSParseError(
                "El reporte SBS de medidas "
                "no contiene un título válido."
            )

        rows: list[
            SBSMeasureFlattenedRow
        ] = []

        for period in ordered_periods:
            resource = (
                resources_by_period[
                    period
                ]
            )

            report = (
                reports_by_period[
                    period
                ]
            )

            cls._validate_pair(
                resource=resource,
                report=report,
            )

            for observation in (
                report.observations
            ):
                category = (
                    observation.category
                    .strip()
                )

                category_level = (
                    observation.category_level
                    .strip()
                )

                measure = (
                    observation.measure
                    .strip()
                )

                if not category:
                    raise SBSParseError(
                        "Se encontró una "
                        "observación SBS de "
                        "medidas sin categoría."
                    )

                if not category_level:
                    raise SBSParseError(
                        "Se encontró una "
                        "observación SBS de "
                        "medidas sin nivel "
                        "jerárquico."
                    )

                if not measure:
                    raise SBSParseError(
                        "Se encontró una "
                        "observación SBS sin "
                        "nombre de medida."
                    )

                rows.append(
                    SBSMeasureFlattenedRow(
                        date=(
                            report.report_date
                        ),
                        year=(
                            report.report_date
                            .year
                        ),
                        month=(
                            report.report_date
                            .month
                        ),
                        category=category,
                        category_level=(
                            category_level
                        ),
                        source_indent=(
                            observation
                            .source_indent
                        ),
                        credit_type=(
                            observation
                            .credit_type
                        ),
                        sector=(
                            observation.sector
                        ),
                        subsector=(
                            observation
                            .subsector
                        ),
                        measure=measure,
                        value=(
                            observation.value
                        ),
                        unit=(
                            observation.unit
                        ),
                        is_total=(
                            observation.is_total
                        ),
                        report_code=(
                            report_code
                        ),
                        report_title=(
                            report.title
                        ),
                        sheet_name=(
                            report.sheet_name
                        ),
                        original_period=(
                            period
                        ),
                        resource_filename=(
                            resource.filename
                        ),
                        resource_url=(
                            resource.url
                        ),
                        source_url=(
                            clean_source_url
                        ),
                    )
                )

        return SBSMeasureFlattenedDataset(
            source=cls.SOURCE,
            title=title,
            frequency=cls.FREQUENCY,
            report_code=report_code,
            source_url=clean_source_url,
            report_count=len(
                reports
            ),
            resource_count=len(
                resources
            ),
            row_count=len(
                rows
            ),
            rows=rows,
        )

    @classmethod
    def _index_resources(
        cls,
        resources: list[
            SBSPeriodResource
        ],
    ) -> dict[
        str,
        SBSPeriodResource,
    ]:
        result: dict[
            str,
            SBSPeriodResource,
        ] = {}

        for resource in resources:
            period = (
                resource.period
            )

            if period in result:
                raise SBSParseError(
                    "Existe más de un "
                    "recurso SBS para "
                    f"el periodo {period}."
                )

            result[
                period
            ] = resource

        return result

    @classmethod
    def _index_reports(
        cls,
        reports: list[
            SBSMeasureTableReport
        ],
    ) -> dict[
        str,
        SBSMeasureTableReport,
    ]:
        result: dict[
            str,
            SBSMeasureTableReport,
        ] = {}

        for report in reports:
            period = (
                f"{report.report_date.year}-"
                f"{report.report_date.month:02d}"
            )

            if period in result:
                raise SBSParseError(
                    "Existe más de un "
                    "reporte SBS de medidas "
                    "para el periodo "
                    f"{period}."
                )

            result[
                period
            ] = report

        return result

    @classmethod
    def _validate_report_codes(
        cls,
        *,
        resources: list[
            SBSPeriodResource
        ],
        reports: list[
            SBSMeasureTableReport
        ],
        expected_code: str,
    ) -> None:
        for resource in resources:
            if (
                resource.report_code
                != expected_code
            ):
                raise SBSParseError(
                    "Los recursos SBS "
                    "pertenecen a códigos "
                    "de reporte diferentes."
                )

        for report in reports:
            if (
                report.report_code
                is not None
                and
                report.report_code
                != expected_code
            ):
                raise SBSParseError(
                    "Los reportes SBS de "
                    "medidas pertenecen a "
                    "códigos diferentes del "
                    "recurso solicitado."
                )

    @staticmethod
    def _validate_pair(
        *,
        resource: SBSPeriodResource,
        report: SBSMeasureTableReport,
    ) -> None:
        if (
            report.report_date.year
            != resource.year
            or
            report.report_date.month
            != resource.month
        ):
            raise SBSParseError(
                "El periodo del recurso SBS "
                "no coincide con la fecha "
                "del reporte de medidas. "
                f"Recurso: {resource.period}. "
                "Reporte: "
                f"{report.report_date}."
            )

        if (
            report.report_code
            is not None
            and
            report.report_code
            != resource.report_code
        ):
            raise SBSParseError(
                "El código del reporte SBS "
                "de medidas no coincide "
                "con el recurso asociado."
            )

    @staticmethod
    def _period_key(
        period: str,
    ) -> tuple[int, int]:
        try:
            (
                year_text,
                month_text,
            ) = period.split(
                "-",
                maxsplit=1,
            )

            return (
                int(year_text),
                int(month_text),
            )

        except (
            ValueError,
            AttributeError,
        ) as exc:
            raise SBSParseError(
                "Periodo SBS inválido "
                "durante el aplanado "
                "de medidas: "
                f"{period}."
            ) from exc