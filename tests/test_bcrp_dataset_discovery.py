import pytest

from automatizador_csv.sources.bcrp.dataset_discovery import (
    BCRPDatasetDiscovery,
)
from automatizador_csv.sources.bcrp.exceptions import (
    BCRPError,
)


MONTHLY_CATEGORY_HTML = """
<html>
    <body>
        <h1>
            Inflación (29 series)
        </h1>

        <h2>
            <a
                href="/estadisticas/series/mensuales/dataset-indice"
            >
                Índice base 2021 - (12 series)
            </a>
        </h2>

        <h2>
            <a
                href="/estadisticas/series/mensuales/dataset-mensual"
            >
                Variación mensual - (13 series)
            </a>
        </h2>

        <h2>
            <a
                href="/estadisticas/series/mensuales/dataset-acumulada"
            >
                Variación acumulada - (1 series)
            </a>
        </h2>

        <h2>
            <a
                href="/estadisticas/series/mensuales/dataset-desestacionalizado"
            >
                Desestacionalizados - (3 series)
            </a>
        </h2>
    </body>
</html>
"""


ANNUAL_CATEGORY_HTML = """
<html>
    <body>
        <h1>
            Inflación (13 series)
        </h1>

        <h2>
            <a
                href="/estadisticas/series/anuales/indices-fin-periodo"
            >
                Índices fin de periodo
                (variación porcentual)
                - (9 series)
            </a>
        </h2>

        <h2>
            <a
                href="/estadisticas/series/anuales/indices-promedio"
            >
                Índices promedio anual
                (variación porcentual)
                - (4 series)
            </a>
        </h2>
    </body>
</html>
"""


def test_discovers_monthly_datasets():
    result = (
        BCRPDatasetDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "mensuales/inflacion"
            ),
            html=(
                MONTHLY_CATEGORY_HTML
            ),
        )
    )

    assert (
        result.frequency
        == "mensual"
    )

    assert (
        result.category_name
        == "Inflación"
    )

    assert (
        result.category_series_count
        == 29
    )

    assert (
        result.dataset_count
        == 4
    )


def test_monthly_dataset_names_and_counts():
    result = (
        BCRPDatasetDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "mensuales/inflacion"
            ),
            html=(
                MONTHLY_CATEGORY_HTML
            ),
        )
    )

    assert [
        (
            dataset.name,
            dataset.series_count,
        )
        for dataset
        in result.datasets
    ] == [
        (
            "Índice base 2021",
            12,
        ),
        (
            "Variación mensual",
            13,
        ),
        (
            "Variación acumulada",
            1,
        ),
        (
            "Desestacionalizados",
            3,
        ),
    ]


def test_discovers_annual_datasets():
    result = (
        BCRPDatasetDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "anuales/inflacion"
            ),
            html=(
                ANNUAL_CATEGORY_HTML
            ),
        )
    )

    assert (
        result.frequency
        == "anual"
    )

    assert (
        result.dataset_count
        == 2
    )

    assert [
        item.series_count
        for item
        in result.datasets
    ] == [
        9,
        4,
    ]


def test_cross_frequency_dataset_is_ignored():
    html = """
    <html>
        <body>
            <h1>
                Prueba (5 series)
            </h1>

            <h2>
                <a
                    href="/estadisticas/series/mensuales/valido"
                >
                    Dataset válido - (5 series)
                </a>
            </h2>

            <h2>
                <a
                    href="/estadisticas/series/anuales/no-valido"
                >
                    Dataset anual - (7 series)
                </a>
            </h2>
        </body>
    </html>
    """

    result = (
        BCRPDatasetDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "mensuales/prueba"
            ),
            html=html,
        )
    )

    assert (
        result.dataset_count
        == 1
    )

    assert (
        result.datasets[0].name
        == "Dataset válido"
    )


def test_external_dataset_link_is_ignored():
    html = """
    <html>
        <body>
            <h1>
                Prueba (5 series)
            </h1>

            <h2>
                <a
                    href="/estadisticas/series/mensuales/valido"
                >
                    Dataset válido - (5 series)
                </a>
            </h2>

            <h2>
                <a
                    href="https://example.com/dataset"
                >
                    Dataset externo - (10 series)
                </a>
            </h2>
        </body>
    </html>
    """

    result = (
        BCRPDatasetDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "mensuales/prueba"
            ),
            html=html,
        )
    )

    assert (
        result.dataset_count
        == 1
    )


def test_specific_dataset_page_is_supported():
    html = """
    <html>
        <body>
            <h1>
                Series Mensuales
                (13 series)
            </h1>

            <h2>
                Índice de precios Lima
                Metropolitana
                (var% mensual)
                - (13 series)
            </h2>
        </body>
    </html>
    """

    source_url = (
        "https://"
        "estadisticas.bcrp.gob.pe/"
        "estadisticas/series/"
        "mensuales/"
        "indice-de-precios-"
        "variacion-mensual"
    )

    result = (
        BCRPDatasetDiscovery
        .parse_html(
            source_url=source_url,
            html=html,
        )
    )

    assert (
        result.dataset_count
        == 1
    )

    assert (
        result.datasets[0].series_count
        == 13
    )

    assert (
        result.datasets[0].url
        == source_url
    )


def test_invalid_host_is_rejected():
    with pytest.raises(
        BCRPError,
        match="BCRPData",
    ):
        (
            BCRPDatasetDiscovery
            .parse_html(
                source_url=(
                    "https://example.com/"
                    "estadisticas/series/"
                    "mensuales/inflacion"
                ),
                html="<html></html>",
            )
        )

def test_category_count_falls_back_to_dataset_sum():
    html = """
    <html>
        <body>
            <h1>
                Inflación
            </h1>

            <h2>
                <a
                    href="/estadisticas/series/mensuales/a"
                >
                    Dataset A - (12 series)
                </a>
            </h2>

            <h2>
                <a
                    href="/estadisticas/series/mensuales/b"
                >
                    Dataset B - (13 series)
                </a>
            </h2>
        </body>
    </html>
    """

    result = (
        BCRPDatasetDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "mensuales/inflacion"
            ),
            html=html,
        )
    )

    assert (
        result.category_series_count
        == 25
    )


def test_discovers_daily_dataset():
    html = """
    <html>
        <body>
            <h1>
                Tipo de cambio
                (12 series)
            </h1>

            <h2>
                <a
                    href="/estadisticas/series/diarias/tipo-de-cambio"
                >
                    Tipo de cambio
                    - (12 series)
                </a>
            </h2>
        </body>
    </html>
    """

    result = (
        BCRPDatasetDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "diarias/tipo-de-cambio"
            ),
            html=html,
        )
    )

    assert (
        result.frequency
        == "diaria"
    )

    assert (
        result.dataset_count
        == 1
    )

    assert (
        result.datasets[0]
        .series_count
        == 12
    )

    assert (
        result.datasets[0].url
        == (
            "https://"
            "estadisticas.bcrp.gob.pe/"
            "estadisticas/series/"
            "diarias/tipo-de-cambio"
        )
    )


def test_discovers_quarterly_dataset():
    html = """
    <html>
        <body>
            <h1>
                Producto bruto interno
                (11 series)
            </h1>

            <h2>
                <a
                    href="/estadisticas/series/trimestrales/pbi-variacion"
                >
                    Producto bruto interno
                    (variación porcentual interanual)
                    - (11 series)
                </a>
            </h2>
        </body>
    </html>
    """

    result = (
        BCRPDatasetDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "trimestrales/pbi-variacion"
            ),
            html=html,
        )
    )

    assert (
        result.frequency
        == "trimestral"
    )

    assert (
        result.dataset_count
        == 1
    )

    assert (
        result.datasets[0]
        .series_count
        == 11
    )


def test_daily_category_can_contain_multiple_datasets():
    html = """
    <html>
        <body>
            <h1>
                Tasas de interés
                (24 series)
            </h1>

            <h2>
                <a
                    href="/estadisticas/series/diarias/tasas-de-interes"
                >
                    Tasas de interés
                    - (20 series)
                </a>
            </h2>

            <h2>
                <a
                    href="/estadisticas/series/diarias/tasas-compensatorias"
                >
                    Tasas compensatorias
                    - (4 series)
                </a>
            </h2>
        </body>
    </html>
    """

    source_url = (
        "https://estadisticas.bcrp.gob.pe/"
        "estadisticas/series/diarias/"
        "tasas-de-interes"
    )

    result = (
        BCRPDatasetDiscovery
        .parse_html(
            source_url=source_url,
            html=html,
        )
    )

    assert result.dataset_count == 2

    assert [
        item.series_count
        for item in result.datasets
    ] == [
        20,
        4,
    ]

    assert (
        result.datasets[0].url
        == source_url
    )