import asyncio
from datetime import date, timedelta

import httpx
import pytest

from automatizador_csv.sources.bcrp.api_client import (
    BCRPApiClient,
    ParsedBatch,
)
from automatizador_csv.sources.bcrp.exceptions import (
    BCRPApiResponseError,
)
from automatizador_csv.sources.bcrp.models import (
    BCRPApiPeriod,
    BCRPApiSeries,
)


def test_large_daily_range_is_split_without_gaps():
    ranges = BCRPApiClient.split_period_range(
        start_period="1995-4-3",
        end_period="2026-9-30",
        frequency="diaria",
    )

    assert len(ranges) == 7
    assert ranges[0][0] == "1995-4-3"
    assert ranges[-1][1] == "2026-9-30"

    previous_end = None

    for start_text, end_text in ranges:
        start = (
            BCRPApiClient
            ._parse_daily_api_period(
                start_text
            )
        )

        end = (
            BCRPApiClient
            ._parse_daily_api_period(
                end_text
            )
        )

        assert (
            end - start
        ).days + 1 <= (
            BCRPApiClient
            .MAX_DAILY_DAYS_PER_REQUEST
        )

        if previous_end is not None:
            assert start == (
                previous_end
                + timedelta(days=1)
            )

        previous_end = end


def test_non_daily_range_is_not_split():
    ranges = BCRPApiClient.split_period_range(
        start_period="1991-1",
        end_period="2026-9",
        frequency="mensual",
    )

    assert ranges == [
        (
            "1991-1",
            "2026-9",
        )
    ]


def test_fetch_many_merges_daily_time_chunks(
    monkeypatch,
):
    requested_urls: list[str] = []

    class FakeResponse:
        status_code = 200

        def __init__(
            self,
            payload: dict,
        ):
            self._payload = payload

        def raise_for_status(
            self,
        ) -> None:
            return None

        def json(
            self,
        ) -> dict:
            return self._payload

    class FakeAsyncClient:
        def __init__(
            self,
            *args,
            **kwargs,
        ):
            pass

        async def __aenter__(
            self,
        ):
            return self

        async def __aexit__(
            self,
            exc_type,
            exc,
            tb,
        ):
            return False

        async def get(
            self,
            url: str,
        ):
            requested_urls.append(
                url
            )

            if (
                "/2026-1-1/2026-1-2/"
                in url
            ):
                periods = [
                    {
                        "name": "01.Ene.26",
                        "values": ["1"],
                    },
                    {
                        "name": "02.Ene.26",
                        "values": ["2"],
                    },
                ]
            else:
                periods = [
                    {
                        "name": "03.Ene.26",
                        "values": ["3"],
                    }
                ]

            return FakeResponse(
                {
                    "config": {
                        "series": [
                            {
                                "name": (
                                    "Serie A"
                                ),
                                "dec": "2",
                            }
                        ]
                    },
                    "periods": periods,
                }
            )

    monkeypatch.setattr(
        "automatizador_csv.sources."
        "bcrp.api_client.httpx.AsyncClient",
        FakeAsyncClient,
    )

    monkeypatch.setattr(
        BCRPApiClient,
        "MAX_DAILY_DAYS_PER_REQUEST",
        2,
    )

    result = asyncio.run(
        BCRPApiClient(
            timeout_seconds=1,
        ).fetch_many(
            codes=["SERIE_A"],
            series_names={
                "SERIE_A": "Serie A",
            },
            start_period="2026-1-1",
            end_period="2026-1-3",
            language="esp",
            frequency="diaria",
        )
    )

    assert len(requested_urls) == 2
    assert result.batch_count == 2
    assert result.period_count == 3

    assert [
        period.period
        for period
        in result.periods
    ] == [
        "01.Ene.26",
        "02.Ene.26",
        "03.Ene.26",
    ]

    assert [
        period.values[
            "SERIE_A"
        ]
        for period
        in result.periods
    ] == [
        "1",
        "2",
        "3",
    ]



def test_merge_batches_sorts_periods_after_time_chunking():
    result = BCRPApiClient.merge_batches(
        requested_codes=["SERIE_A"],
        batches=[
            ParsedBatch(
                codes=["SERIE_A"],
                series=[
                    BCRPApiSeries(
                        code="SERIE_A",
                        name="Serie A",
                        decimals=2,
                    )
                ],
                periods=[
                    BCRPApiPeriod(
                        period="03.Ene.26",
                        values={
                            "SERIE_A": "3",
                        },
                    )
                ],
            ),
            ParsedBatch(
                codes=["SERIE_A"],
                series=[
                    BCRPApiSeries(
                        code="SERIE_A",
                        name="Serie A",
                        decimals=2,
                    )
                ],
                periods=[
                    BCRPApiPeriod(
                        period="01.Ene.26",
                        values={
                            "SERIE_A": "1",
                        },
                    )
                ],
            ),
        ],
        frequency="diaria",
    )

    assert [
        period.period
        for period
        in result.periods
    ] == [
        "01.Ene.26",
        "03.Ene.26",
    ]

def test_fetch_many_retries_incomplete_transport(
    monkeypatch,
):
    attempts = 0

    class FakeResponse:
        status_code = 200

        def raise_for_status(
            self,
        ) -> None:
            return None

        def json(
            self,
        ) -> dict:
            return {
                "config": {
                    "series": [
                        {
                            "name": "Serie A",
                            "dec": "2",
                        }
                    ]
                },
                "periods": [
                    {
                        "name": "Ene.2026",
                        "values": ["10"],
                    }
                ],
            }

    class FakeAsyncClient:
        def __init__(
            self,
            *args,
            **kwargs,
        ):
            pass

        async def __aenter__(
            self,
        ):
            return self

        async def __aexit__(
            self,
            exc_type,
            exc,
            tb,
        ):
            return False

        async def get(
            self,
            url: str,
        ):
            nonlocal attempts

            attempts += 1

            if attempts < 3:
                raise (
                    httpx
                    .RemoteProtocolError(
                        "incomplete chunked read"
                    )
                )

            return FakeResponse()

    monkeypatch.setattr(
        "automatizador_csv.sources."
        "bcrp.api_client.httpx.AsyncClient",
        FakeAsyncClient,
    )

    monkeypatch.setattr(
        BCRPApiClient,
        "RETRY_BACKOFF_SECONDS",
        0,
    )

    result = asyncio.run(
        BCRPApiClient(
            timeout_seconds=1,
        ).fetch_many(
            codes=["SERIE_A"],
            series_names={
                "SERIE_A": "Serie A",
            },
            start_period="2026-1",
            end_period="2026-1",
            language="esp",
            frequency="mensual",
        )
    )

    assert attempts == 3
    assert result.period_count == 1
    assert (
        result.periods[0]
        .values["SERIE_A"]
        == "10"
    )
def test_fetch_many_repairs_malformed_daily_value(
    monkeypatch,
):
    requested_urls: list[str] = []

    class FakeResponse:
        status_code = 200

        def __init__(
            self,
            payload=None,
            text="",
        ):
            self._payload = payload
            self.text = text

        def raise_for_status(
            self,
        ) -> None:
            return None

        def json(
            self,
        ) -> dict:
            return self._payload

    class FakeAsyncClient:
        def __init__(
            self,
            *args,
            **kwargs,
        ):
            pass

        async def __aenter__(
            self,
        ):
            return self

        async def __aexit__(
            self,
            exc_type,
            exc,
            tb,
        ):
            return False

        async def get(
            self,
            url: str,
        ):
            requested_urls.append(
                url
            )

            if "/json/" in url:
                return FakeResponse(
                    payload={
                        "config": {
                            "series": [
                                {
                                    "name": (
                                        "Tasa de Referencia"
                                    ),
                                    "dec": "2",
                                }
                            ]
                        },
                        "periods": [
                            {
                                "name": (
                                    "14.Set.17"
                                ),
                                "values": [
                                    "3.7512301,"
                                    "2011-04-07,"
                                    "3.75"
                                ],
                            }
                        ],
                    }
                )

            return FakeResponse(
                text=(
                    '"14.Set.17","3.75"<br>'
                )
            )

    monkeypatch.setattr(
        "automatizador_csv.sources."
        "bcrp.api_client.httpx.AsyncClient",
        FakeAsyncClient,
    )

    monkeypatch.setattr(
        BCRPApiClient,
        "RETRY_BACKOFF_SECONDS",
        0,
    )

    result = asyncio.run(
        BCRPApiClient(
            timeout_seconds=1,
        ).fetch_many(
            codes=[
                "PD12301MD"
            ],
            series_names={
                "PD12301MD":
                    "Tasa de Referencia",
            },
            start_period="2017-9-14",
            end_period="2017-9-14",
            language="esp",
            frequency="diaria",
        )
    )

    assert (
        result.periods[0]
        .values["PD12301MD"]
        == "3.75"
    )

    assert requested_urls == [
        (
            "https://estadisticas.bcrp.gob.pe/"
            "estadisticas/series/api/"
            "PD12301MD/json/"
            "2017-9-14/2017-9-14/esp"
        ),
        (
            "https://estadisticas.bcrp.gob.pe/"
            "estadisticas/series/diarias/"
            "resultados/PD12301MD/html/"
            "2017-09-14/2017-09-14/"
        ),
    ]


def test_valid_daily_value_does_not_trigger_fallback(
    monkeypatch,
):
    requested_urls: list[str] = []

    class FakeResponse:
        status_code = 200
        text = ""

        def raise_for_status(
            self,
        ) -> None:
            return None

        def json(
            self,
        ) -> dict:
            return {
                "config": {
                    "series": [
                        {
                            "name": (
                                "Tasa de Referencia"
                            ),
                            "dec": "2",
                        }
                    ]
                },
                "periods": [
                    {
                        "name": "14.Set.17",
                        "values": ["3.75"],
                    }
                ],
            }

    class FakeAsyncClient:
        def __init__(
            self,
            *args,
            **kwargs,
        ):
            pass

        async def __aenter__(
            self,
        ):
            return self

        async def __aexit__(
            self,
            exc_type,
            exc,
            tb,
        ):
            return False

        async def get(
            self,
            url: str,
        ):
            requested_urls.append(
                url
            )

            return FakeResponse()

    monkeypatch.setattr(
        "automatizador_csv.sources."
        "bcrp.api_client.httpx.AsyncClient",
        FakeAsyncClient,
    )

    result = asyncio.run(
        BCRPApiClient(
            timeout_seconds=1,
        ).fetch_many(
            codes=[
                "PD12301MD"
            ],
            series_names={
                "PD12301MD":
                    "Tasa de Referencia",
            },
            start_period="2017-9-14",
            end_period="2017-9-14",
            language="esp",
            frequency="diaria",
        )
    )

    assert (
        result.periods[0]
        .values["PD12301MD"]
        == "3.75"
    )

    assert len(
        requested_urls
    ) == 1


def test_series_name_match_rank_repairs_bcrp_mojibake():

    rank = BCRPApiClient._series_name_match_rank(
        api_name=(
            "Tasas de interés - "
            "Créditos por regulación monetaria, S/"
        ),
        expected_name=(
            "CrÃ©ditos por regulaciÃ³n monetaria, S/"
        ),
    )

    assert rank == 1


def test_request_json_accepts_known_bcrp_xdebug_tail():
    payload = {
        "config": {
            "series": [],
        },
        "periods": [],
    }

    class FakeResponse:
        status_code = 200

        text = (
            '{"config":{"series":[]},"periods":[]}'
            "<br />\n"
            "<font size='1'>"
            "<table class='xdebug-error xe-notice'>"
            "<tr><th>"
            "Notice: Undefined offset: 1 "
            "in /var/www/html/estadisticas/"
            "application/views/scripts/api/index.phtml"
            "</th></tr>"
            "</table>"
            "</font>"
        )

        def raise_for_status(
            self,
        ) -> None:
            return None

        def json(
            self,
        ):
            raise ValueError(
                "Extra data"
            )

    class FakeClient:
        async def get(
            self,
            url: str,
        ):
            return FakeResponse()

    result = asyncio.run(
        BCRPApiClient(
            timeout_seconds=1,
        )._request_json_with_retries(
            client=FakeClient(),
            url="https://example.test/bcrp",
        )
    )

    assert result == payload


def test_request_json_rejects_unknown_trailing_content(
    monkeypatch,
):
    class FakeResponse:
        status_code = 200

        text = (
            '{"config":{"series":[]},"periods":[]}'
            "<html>"
            "unexpected trailing content"
            "</html>"
        )

        def raise_for_status(
            self,
        ) -> None:
            return None

        def json(
            self,
        ):
            raise ValueError(
                "Extra data"
            )

    attempts = 0

    class FakeClient:
        async def get(
            self,
            url: str,
        ):
            nonlocal attempts
            attempts += 1
            return FakeResponse()

    monkeypatch.setattr(
        BCRPApiClient,
        "RETRY_BACKOFF_SECONDS",
        0,
    )

    with pytest.raises(
        BCRPApiResponseError,
        match="contenido inesperado",
    ):
        asyncio.run(
            BCRPApiClient(
                timeout_seconds=1,
            )._request_json_with_retries(
                client=FakeClient(),
                url="https://example.test/bcrp",
            )
        )

    assert (
        attempts
        == BCRPApiClient.MAX_REQUEST_ATTEMPTS
    )

def test_request_json_retries_temporary_invalid_json(
    monkeypatch,
):
    attempts = 0

    payload = {
        "config": {
            "series": [],
        },
        "periods": [],
    }

    class FakeResponse:
        status_code = 200

        def __init__(
            self,
            *,
            valid: bool,
        ):
            self.valid = valid

            self.text = (
                '{"config":{"series":[]},'
                '"periods":[]}'
                if valid
                else "<html>temporary error</html>"
            )

        def raise_for_status(
            self,
        ) -> None:
            return None

        def json(
            self,
        ):
            if not self.valid:
                raise ValueError(
                    "Invalid JSON"
                )

            return payload

    class FakeClient:
        async def get(
            self,
            url: str,
        ):
            nonlocal attempts

            attempts += 1

            return FakeResponse(
                valid=(
                    attempts == 3
                )
            )

    monkeypatch.setattr(
        BCRPApiClient,
        "RETRY_BACKOFF_SECONDS",
        0,
    )

    result = asyncio.run(
        BCRPApiClient(
            timeout_seconds=1,
        )._request_json_with_retries(
            client=FakeClient(),
            url=(
                "https://example.test/"
                "bcrp"
            ),
        )
    )

    assert attempts == 3
    assert result == payload