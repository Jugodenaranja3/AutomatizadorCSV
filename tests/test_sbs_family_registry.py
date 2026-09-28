import pytest

from automatizador_csv.sources.sbs.excel_exporter import (
    SBSExcelExporter,
)
from automatizador_csv.sources.sbs.exceptions import (
    SBSPipelineError,
)
from automatizador_csv.sources.sbs.family_registry import (
    SBSFamilyRegistry,
)
from automatizador_csv.sources.sbs.flattener import (
    SBSFlattener,
)
from automatizador_csv.sources.sbs.measure_table_excel_exporter import (
    SBSMeasureTableExcelExporter,
)
from automatizador_csv.sources.sbs.measure_table_flattener import (
    SBSMeasureTableFlattener,
)
from automatizador_csv.sources.sbs.measure_table_parser import (
    SBSMeasureTableParser,
)
from automatizador_csv.sources.sbs.parser import (
    SBSXlsParser,
)


def test_resolves_matrix_entity_family():
    handler = (
        SBSFamilyRegistry.resolve(
            "C-1216"
        )
    )

    assert (
        handler.family
        == "matrix_entity"
    )

    assert (
        handler.parser
        is SBSXlsParser
    )

    assert (
        handler.flattener
        is SBSFlattener
    )


def test_resolves_measure_table_family():
    handler = (
        SBSFamilyRegistry.resolve(
            "B-2311"
        )
    )

    assert (
        handler.family
        == "measure_table"
    )

    assert (
        handler.parser
        is SBSMeasureTableParser
    )

    assert (
        handler.flattener
        is SBSMeasureTableFlattener
    )


def test_resolves_matrix_entity_exporter():
    handler = (
        SBSFamilyRegistry.resolve(
            "C-1216"
        )
    )

    assert (
        handler.exporter
        is SBSExcelExporter
    )


def test_resolves_measure_table_exporter():
    handler = (
        SBSFamilyRegistry.resolve(
            "B-2311"
        )
    )

    assert (
        handler.exporter
        is SBSMeasureTableExcelExporter
    )


def test_normalizes_report_code():
    handler = (
        SBSFamilyRegistry.resolve(
            "  b-2311  "
        )
    )

    assert (
        handler.family
        == "measure_table"
    )


def test_rejects_unregistered_report():
    with pytest.raises(
        SBSPipelineError,
        match=(
            "no tiene una familia"
        ),
    ):
        SBSFamilyRegistry.resolve(
            "X-9999"
        )