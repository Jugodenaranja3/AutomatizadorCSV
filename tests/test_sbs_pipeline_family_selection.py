import asyncio
from datetime import date
from decimal import Decimal
from pathlib import Path

from automatizador_csv.sources.sbs.models import (
    SBSDiscoveryResult,
    SBSMeasure,
    SBSMeasureFlattenedDataset,
    SBSMeasureObservation,
    SBSMeasureTableReport,
    SBSPeriodResource,
)
from automatizador_csv.sources.sbs.pipeline import (
    SBSPipeline,
)


SOURCE_URL = (
    "https://www.sbs.gob.pe/"
    "app/stats_net/stats/"
    "EstadisticaSistemaFinancieroResultados.aspx"
    "?c=B-2311"
)


def make_resource():
    return SBSPeriodResource(
        report_code="B-2311",
        year=2026,
        month=7,
        month_name="Julio",
        url=(
            "https://intranet2.sbs.gob.pe/"
            "estadistica/financiera/"
            "2026/Julio/"
            "B-2311-jl2026.XLS"
        ),
        filename=(
            "B-2311-jl2026.XLS"
        ),
    )


class FakeDiscovery:
    async def discover(
        self,
        source_url,
    ):
        assert (
            source_url
            == SOURCE_URL
        )

        resource = (
            make_resource()
        )

        return SBSDiscoveryResult(
            source="SBS",
            report_code="B-2311",
            source_url=SOURCE_URL,
            resources=[
                resource
            ],
        )


class FakeDownloader:
    async def download(
        self,
        resource,
        destination_dir,
        *,
        overwrite=False,
    ):
        return (
            Path(destination_dir)
            / resource.filename
        )


class FakeMeasureParser:
    @classmethod
    def parse(
        cls,
        path,
    ):
        return SBSMeasureTableReport(
            source="SBS",
            report_code="B-2311",
            title=(
                "Créditos Directos y "
                "Número de Deudores de "
                "la Banca Múltiple"
            ),
            report_date=date(
                2026,
                7,
                31,
            ),
            report_unit=(
                "(En miles de soles)"
            ),
            sheet_name="4",
            measures=[
                SBSMeasure(
                    column_index=4,
                    name=(
                        "Total Créditos "
                        "Directos"
                    ),
                    unit=(
                        "(En miles de soles)"
                    ),
                )
            ],
            observations=[
                SBSMeasureObservation(
                    category=(
                        "TOTAL DE CRÉDITOS"
                    ),
                    category_level="total",
                    source_indent=0,
                    credit_type=None,
                    sector=None,
                    subsector=None,
                    measure=(
                        "Total Créditos "
                        "Directos"
                    ),
                    value=Decimal(
                        "395941293.57169"
                    ),
                    unit=(
                        "(En miles de soles)"
                    ),
                    is_total=True,
                )
            ],
            notes=[],
            source_path=str(
                path
            ),
        )


def test_pipeline_selects_measure_table_flattener():
    pipeline = SBSPipeline(
        discovery=FakeDiscovery(),
        downloader=FakeDownloader(),
        parser=FakeMeasureParser,
    )

    result = asyncio.run(
        pipeline.process(
            SOURCE_URL,
            start_period="2026-07",
            end_period="2026-07",
        )
    )

    assert (
        isinstance(
            result.flattened,
            SBSMeasureFlattenedDataset,
        )
    )

    assert (
        result.report_count
        == 1
    )

    assert (
        result.observation_count
        == 1
    )

    assert (
        result.flattened.row_count
        == 1
    )

    row = (
        result.flattened.rows[0]
    )

    assert (
        row.category
        == "TOTAL DE CRÉDITOS"
    )

    assert (
        row.category_level
        == "total"
    )

    assert row.is_total is True

    assert (
        row.value
        == Decimal(
            "395941293.57169"
        )
    )

    assert (
        row.original_period
        == "2026-07"
    )