import pytest

from automatizador_csv.sources.bcrp.api_client import (
    BCRPApiClient,
)
from automatizador_csv.sources.bcrp.exceptions import (
    BCRPApiError,
    BCRPApiResponseError,
)


def test_split_codes_in_batches_of_ten():
    codes = [
        f"PN{number:05d}PM"
        for number in range(1, 13)
    ]

    batches = BCRPApiClient.split_codes(codes)

    assert len(batches) == 2
    assert len(batches[0]) == 10
    assert len(batches[1]) == 2


def test_build_api_url():
    url = BCRPApiClient.build_url(
        codes=["PN38705PM", "PN38706PM"],
        start_period="2024-1",
        end_period="2024-3",
        language="esp",
    )

    assert url == (
        "https://estadisticas.bcrp.gob.pe/"
        "estadisticas/series/api/"
        "PN38705PM-PN38706PM/"
        "json/2024-1/2024-3/esp"
    )


def test_rejects_more_than_ten_in_single_url():
    codes = [
        f"PN{number:05d}PM"
        for number in range(1, 12)
    ]

    with pytest.raises(BCRPApiError):
        BCRPApiClient.build_url(codes=codes)


def test_parse_api_payload():
    payload = {
        "config": {
            "title": "Dataset de prueba",
            "series": [
                {
                    "name": "Dataset de prueba - Serie A",
                    "dec": "2",
                },
                {
                    "name": "Dataset de prueba - Serie B",
                    "dec": "3",
                },
            ],
        },
        "periods": [
            {
                "name": "Ene.2024",
                "values": [
                    "100.25",
                    "200.125",
                ],
            },
            {
                "name": "Feb.2024",
                "values": [
                    "101.50",
                    "n.d.",
                ],
            },
        ],
    }

    result = BCRPApiClient.parse_payload(
        requested_codes=[
            "PN00001PM",
            "PN00002PM",
        ],
        expected_names={
            "PN00001PM": "Serie A",
            "PN00002PM": "Serie B",
        },
        payload=payload,
    )

    assert len(result.series) == 2
    assert result.series[0].code == "PN00001PM"
    assert result.series[0].decimals == 2

    assert len(result.periods) == 2

    assert (
        result.periods[0].values["PN00001PM"]
        == "100.25"
    )

    assert (
        result.periods[1].values["PN00002PM"]
        == "n.d."
    )


def test_maps_reordered_bcrp_response_correctly():
    """
    Regresión del comportamiento real observado:

    Solicitud:
    PN39521PM
    PN38708PM

    BCRP responde:
    PN38708PM
    PN39521PM

    El cliente debe asociar cada valor al código correcto.
    """

    payload = {
        "config": {
            "title": (
                "Índice de precios Lima Metropolitana "
                "(índice Dic.2021 = 100)"
            ),
            "series": [
                {
                    "name": (
                        "Índice de precios Lima Metropolitana "
                        "(índice Dic.2021 = 100) - "
                        "IPC Subyacente"
                    ),
                    "dec": "2",
                },
                {
                    "name": (
                        "Índice de precios Lima Metropolitana "
                        "(índice Dic.2021 = 100) - "
                        "IPC Alimentos y Energía"
                    ),
                    "dec": "2",
                },
            ],
        },
        "periods": [
            {
                "name": "Ene.2024",
                "values": [
                    "111.32769292314",
                    "116.115055430846",
                ],
            }
        ],
    }

    result = BCRPApiClient.parse_payload(
        requested_codes=[
            "PN39521PM",
            "PN38708PM",
        ],
        expected_names={
            "PN39521PM": "IPC Alimentos y Energía",
            "PN38708PM": "IPC Subyacente",
        },
        payload=payload,
    )

    # La representación final vuelve al orden solicitado.
    assert result.series[0].code == "PN39521PM"
    assert result.series[1].code == "PN38708PM"

    # Pero los valores deben quedar vinculados según
    # el orden REAL devuelto por BCRP.
    assert (
        result.periods[0].values["PN38708PM"]
        == "111.32769292314"
    )

    assert (
        result.periods[0].values["PN39521PM"]
        == "116.115055430846"
    )


def test_rejects_unidentified_series():
    payload = {
        "config": {
            "series": [
                {
                    "name": "Dataset - Serie desconocida",
                    "dec": "2",
                }
            ]
        },
        "periods": [
            {
                "name": "Ene.2024",
                "values": ["10"],
            }
        ],
    }

    with pytest.raises(BCRPApiResponseError):
        BCRPApiClient.parse_payload(
            requested_codes=["PN00001PM"],
            expected_names={
                "PN00001PM": "Serie esperada",
            },
            payload=payload,
        )
