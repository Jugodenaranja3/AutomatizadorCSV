import asyncio

import httpx
import pytest

from automatizador_csv.sources.sbs.downloader import (
    SBSResourceDownloader,
)
from automatizador_csv.sources.sbs.exceptions import (
    SBSDownloadError,
)
from automatizador_csv.sources.sbs.models import (
    SBSPeriodResource,
)


OLE_SIGNATURE = bytes.fromhex(
    "D0CF11E0A1B11AE1"
)


def make_resource(
    *,
    url=(
        "https://intranet2.sbs.gob.pe/"
        "estadistica/financiera/2026/"
        "Julio/C-1216-jl2026.XLS"
    ),
    filename=(
        "C-1216-jl2026.XLS"
    ),
):
    return SBSPeriodResource(
        report_code="C-1216",
        year=2026,
        month=7,
        month_name="Julio",
        url=url,
        filename=filename,
    )


def test_downloads_valid_xls(
    tmp_path,
):
    expected_content = (
        OLE_SIGNATURE
        + b"\x00" * 128
    )

    def handler(
        request: httpx.Request,
    ):
        return httpx.Response(
            200,
            content=expected_content,
            request=request,
        )

    downloader = (
        SBSResourceDownloader(
            transport=(
                httpx.MockTransport(
                    handler
                )
            )
        )
    )

    result = asyncio.run(
        downloader.download(
            make_resource(),
            tmp_path,
        )
    )

    assert result.exists()

    assert (
        result.name
        == "C-1216-jl2026.XLS"
    )

    assert (
        result.read_bytes()
        == expected_content
    )


def test_rejects_non_xls_response(
    tmp_path,
):
    html = (
        b"<html>"
        b"<body>Error</body>"
        b"</html>"
    )

    def handler(
        request: httpx.Request,
    ):
        return httpx.Response(
            200,
            content=html,
            request=request,
        )

    downloader = (
        SBSResourceDownloader(
            transport=(
                httpx.MockTransport(
                    handler
                )
            )
        )
    )

    with pytest.raises(
        SBSDownloadError,
        match=(
            "no devolvió un XLS"
        ),
    ):
        asyncio.run(
            downloader.download(
                make_resource(),
                tmp_path,
            )
        )


def test_rejects_non_sbs_domain(
    tmp_path,
):
    downloader = (
        SBSResourceDownloader()
    )

    resource = make_resource(
        url=(
            "https://example.com/"
            "C-1216-jl2026.XLS"
        )
    )

    with pytest.raises(
        SBSDownloadError,
        match=(
            "dominio oficial SBS"
        ),
    ):
        asyncio.run(
            downloader.download(
                resource,
                tmp_path,
            )
        )


def test_does_not_overwrite_existing_file(
    tmp_path,
):
    resource = make_resource()

    existing = (
        tmp_path
        / resource.filename
    )

    existing.write_bytes(
        b"original"
    )

    downloader = (
        SBSResourceDownloader()
    )

    with pytest.raises(
        SBSDownloadError,
        match="ya existe",
    ):
        asyncio.run(
            downloader.download(
                resource,
                tmp_path,
            )
        )

    assert (
        existing.read_bytes()
        == b"original"
    )