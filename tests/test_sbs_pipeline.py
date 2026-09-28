import asyncio
from datetime import date
from pathlib import Path

import pytest

from automatizador_csv.sources.sbs.exceptions import (
    SBSPipelineError,
)
from automatizador_csv.sources.sbs.models import (
    SBSDiscoveryResult,
    SBSPeriodResource,
    SBSReport,
)
from automatizador_csv.sources.sbs.pipeline import (
    SBSPipeline,
)


SOURCE_URL = (
    "https://www.sbs.gob.pe/"
    "app/stats_net/stats/"
    "EstadisticaSistemaFinancieroResultados.aspx"
    "?c=C-1216"
)


MONTH_NAMES = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Setiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}


def make_resource(
    year: int,
    month: int,
    *,
    suffix: str = "",
) -> SBSPeriodResource:
    filename = (
        f"C-1216-{year}-{month:02d}"
        f"{suffix}.XLS"
    )

    return SBSPeriodResource(
        report_code="C-1216",
        year=year,
        month=month,
        month_name=(
            MONTH_NAMES[month]
        ),
        url=(
            "https://intranet2.sbs.gob.pe/"
            "estadistica/financiera/"
            f"{year}/"
            f"{MONTH_NAMES[month]}/"
            f"{filename}"
        ),
        filename=filename,
    )


def make_discovery(
    resources,
):
    resources = sorted(
        resources,
        key=lambda item: (
            item.year,
            item.month,
        ),
    )

    return SBSDiscoveryResult(
        source="SBS",
        report_code="C-1216",
        source_url=SOURCE_URL,
        resources=resources,
    )


class FakeDiscovery:
    def __init__(
        self,
        result,
    ):
        self.result = result

    async def discover(
        self,
        source_url,
    ):
        assert (
            source_url
            == SOURCE_URL
        )

        return self.result


class FakeDownloader:
    def __init__(self):
        self.downloaded = []

    async def download(
        self,
        resource,
        destination_dir,
        *,
        overwrite=False,
    ):
        self.downloaded.append(
            resource.period
        )

        return (
            Path(destination_dir)
            / resource.filename
        )


class FakeParser:
    def __init__(
        self,
        resources,
        *,
        overrides=None,
    ):
        self.resources = {
            resource.filename:
            resource
            for resource
            in resources
        }

        self.overrides = (
            overrides
            or {}
        )

    def parse(
        self,
        path,
    ):
        filename = (
            Path(path).name
        )

        resource = (
            self.resources[
                filename
            ]
        )

        report_date = (
            self.overrides.get(
                resource.period,
                date(
                    resource.year,
                    resource.month,
                    28,
                ),
            )
        )

        return SBSReport(
            source="SBS",
            report_code=(
                resource.report_code
            ),
            title="Reporte SBS de prueba",
            report_date=report_date,
            unit="(En miles de soles)",
            sheet_name="CM",
            entities=[],
            observations=[],
            notes=[],
            ignored_columns=[],
            source_path=str(path),
        )


def make_pipeline(
    resources,
    *,
    overrides=None,
):
    discovery_result = (
        make_discovery(
            resources
        )
    )

    downloader = (
        FakeDownloader()
    )

    parser = FakeParser(
        resources,
        overrides=overrides,
    )

    pipeline = SBSPipeline(
        discovery=(
            FakeDiscovery(
                discovery_result
            )
        ),
        downloader=downloader,
        parser=parser,
    )

    return (
        pipeline,
        downloader,
    )


def test_processes_only_published_resources_and_reports_missing_months():
    resources = [
        make_resource(
            2026,
            1,
        ),
        make_resource(
            2026,
            3,
        ),
    ]

    (
        pipeline,
        downloader,
    ) = make_pipeline(
        resources
    )

    result = asyncio.run(
        pipeline.process(
            SOURCE_URL,
            start_period="2026-01",
            end_period="2026-03",
        )
    )

    assert (
        result.start_period
        == "2026-01"
    )

    assert (
        result.end_period
        == "2026-03"
    )

    assert (
        result.resource_count
        == 2
    )

    assert (
        result.report_count
        == 2
    )

    assert (
        result.missing_periods
        == ["2026-02"]
    )

    assert (
        downloader.downloaded
        == [
            "2026-01",
            "2026-03",
        ]
    )


def test_rejects_start_after_end():
    resources = [
        make_resource(
            2026,
            1,
        ),
        make_resource(
            2026,
            7,
        ),
    ]

    (
        pipeline,
        _,
    ) = make_pipeline(
        resources
    )

    with pytest.raises(
        SBSPipelineError,
        match="periodo inicial",
    ):
        asyncio.run(
            pipeline.process(
                SOURCE_URL,
                start_period=(
                    "2026-07"
                ),
                end_period=(
                    "2026-01"
                ),
            )
        )


def test_rejects_range_before_available_start():
    resources = [
        make_resource(
            2026,
            3,
        ),
        make_resource(
            2026,
            7,
        ),
    ]

    (
        pipeline,
        _,
    ) = make_pipeline(
        resources
    )

    with pytest.raises(
        SBSPipelineError,
        match=(
            "comienza en 2026-03"
        ),
    ):
        asyncio.run(
            pipeline.process(
                SOURCE_URL,
                start_period=(
                    "2026-01"
                ),
                end_period=(
                    "2026-04"
                ),
            )
        )


def test_requires_explicit_start_and_end():
    resources = [
        make_resource(
            2026,
            1,
        ),
    ]

    (
        pipeline,
        _,
    ) = make_pipeline(
        resources
    )

    with pytest.raises(
        SBSPipelineError,
        match=(
            "requiere indicar"
        ),
    ):
        asyncio.run(
            pipeline.process(
                SOURCE_URL,
                start_period=None,
                end_period=None,
            )
        )


def test_rejects_report_date_that_does_not_match_resource_period():
    resources = [
        make_resource(
            2026,
            7,
        ),
    ]

    (
        pipeline,
        _,
    ) = make_pipeline(
        resources,
        overrides={
            "2026-07":
            date(
                2026,
                6,
                30,
            )
        },
    )

    with pytest.raises(
        SBSPipelineError,
        match=(
            "fecha interna"
        ),
    ):
        asyncio.run(
            pipeline.process(
                SOURCE_URL,
                start_period=(
                    "2026-07"
                ),
                end_period=(
                    "2026-07"
                ),
            )
        )


def test_rejects_duplicate_resources_for_same_period():
    resources = [
        make_resource(
            2026,
            7,
        ),
        make_resource(
            2026,
            7,
            suffix="-duplicado",
        ),
    ]

    discovery = (
        make_discovery(
            resources
        )
    )

    pipeline = SBSPipeline(
        discovery=(
            FakeDiscovery(
                discovery
            )
        ),
        downloader=(
            FakeDownloader()
        ),
        parser=(
            FakeParser(
                resources
            )
        ),
    )

    with pytest.raises(
        SBSPipelineError,
        match=(
            "más de un recurso"
        ),
    ):
        asyncio.run(
            pipeline.process(
                SOURCE_URL,
                start_period=(
                    "2026-07"
                ),
                end_period=(
                    "2026-07"
                ),
            )
        )