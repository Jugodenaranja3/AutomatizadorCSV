import pytest

from automatizador_csv.sources.sbs.discovery import (
    SBSResourceDiscovery,
)
from automatizador_csv.sources.sbs.exceptions import (
    SBSDiscoveryError,
)


SOURCE_URL = (
    "https://www.sbs.gob.pe/"
    "app/stats_net/stats/"
    "EstadisticaSistemaFinancieroResultados.aspx"
    "?c=C-1216"
)


HTML = """
<html>
    <body>
        <a
            href="https://intranet2.sbs.gob.pe/estadistica/financiera/2026/Enero/C-1216-en2026.XLS"
        >
            Enero
        </a>

        <a
            href="https://intranet2.sbs.gob.pe/estadistica/financiera/2026/Julio/C-1216-jl2026.XLS"
        >
            Julio
        </a>

        <a
            href="https://intranet2.sbs.gob.pe/estadistica/financiera/2025/Setiembre/C-1216-se2025.XLS"
        >
            Setiembre
        </a>

        <a
            href="https://intranet2.sbs.gob.pe/estadistica/financiera/2026/Julio/C-1216-jl2026.XLS"
        >
            Julio duplicado
        </a>

        <a
            href="https://intranet2.sbs.gob.pe/estadistica/financiera/2026/Julio/C-9999-jl2026.XLS"
        >
            Otro reporte
        </a>

        <a
            href="/documento.pdf"
        >
            PDF
        </a>
    </body>
</html>
"""


def test_discovers_only_real_report_resources():
    result = (
        SBSResourceDiscovery
        .parse_html(
            source_url=(
                SOURCE_URL
            ),
            html=HTML,
        )
    )

    assert (
        result.source
        == "SBS"
    )

    assert (
        result.report_code
        == "C-1216"
    )

    assert (
        result.resource_count
        == 3
    )

    assert [
        resource.period
        for resource
        in result.resources
    ] == [
        "2025-09",
        "2026-01",
        "2026-07",
    ]


def test_does_not_invent_missing_months():
    result = (
        SBSResourceDiscovery
        .parse_html(
            source_url=(
                SOURCE_URL
            ),
            html=HTML,
        )
    )

    assert (
        result.find(
            year=2026,
            month=2,
        )
        is None
    )

    july = result.find(
        year=2026,
        month=7,
    )

    assert july is not None

    assert (
        july.filename
        == "C-1216-jl2026.XLS"
    )


def test_exposes_real_available_range():
    result = (
        SBSResourceDiscovery
        .parse_html(
            source_url=(
                SOURCE_URL
            ),
            html=HTML,
        )
    )

    assert (
        result.start_period
        == "2025-09"
    )

    assert (
        result.end_period
        == "2026-07"
    )


def test_fails_if_page_has_no_matching_xls():
    with pytest.raises(
        SBSDiscoveryError,
        match=(
            "No se encontraron "
            "archivos XLS"
        ),
    ):
        (
            SBSResourceDiscovery
            .parse_html(
                source_url=(
                    SOURCE_URL
                ),
                html=(
                    "<html>"
                    "<a href='otro.pdf'>"
                    "PDF"
                    "</a>"
                    "</html>"
                ),
            )
        )