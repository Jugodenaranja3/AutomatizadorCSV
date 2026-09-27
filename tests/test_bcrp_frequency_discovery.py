import pytest

from automatizador_csv.sources.bcrp.exceptions import (
    BCRPError,
)
from automatizador_csv.sources.bcrp.frequency_discovery import (
    BCRPFrequencyDiscovery,
)


MONTHLY_ANNUAL_HTML = """
<html>
    <body>
        <ul>
            <li>
                <a
                    href="/estadisticas/series/mensuales/inflacion"
                >
                    MENSUALES
                </a>
            </li>

            <li>
                <a
                    href="/estadisticas/series/anuales/inflacion"
                >
                    ANUALES
                </a>
            </li>
        </ul>
    </body>
</html>
"""


THREE_FREQUENCIES_HTML = """
<html>
    <body>
        <div>
            <a
                href="/estadisticas/series/mensuales/pbi-por-sectores"
            >
                MENSUALES
            </a>

            <a
                href="/estadisticas/series/trimestrales/pbi-por-sectores"
            >
                TRIMESTRALES
            </a>

            <a
                href="/estadisticas/series/anuales/pbi-por-sectores"
            >
                ANUALES
            </a>
        </div>
    </body>
</html>
"""


def test_discovers_monthly_and_annual():
    result = (
        BCRPFrequencyDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "mensuales/"
                "indice-de-precios-"
                "variacion-mensual"
            ),
            html=MONTHLY_ANNUAL_HTML,
        )
    )

    assert (
        result.current_frequency
        == "mensual"
    )

    assert [
        item.key
        for item in result.frequencies
    ] == [
        "mensual",
        "anual",
    ]


def test_frequency_urls_are_real_links():
    result = (
        BCRPFrequencyDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "mensuales/"
                "indice-de-precios-"
                "variacion-mensual"
            ),
            html=MONTHLY_ANNUAL_HTML,
        )
    )

    monthly = (
        result.frequencies[0]
    )

    annual = (
        result.frequencies[1]
    )

    assert monthly.url == (
        "https://"
        "estadisticas.bcrp.gob.pe/"
        "estadisticas/series/"
        "mensuales/inflacion"
    )

    assert annual.url == (
        "https://"
        "estadisticas.bcrp.gob.pe/"
        "estadisticas/series/"
        "anuales/inflacion"
    )


def test_discovers_three_frequencies():
    result = (
        BCRPFrequencyDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "trimestrales/"
                "producto-bruto-interno-"
                "variaciones-porcentuales"
            ),
            html=(
                THREE_FREQUENCIES_HTML
            ),
        )
    )

    assert (
        result.current_frequency
        == "trimestral"
    )

    assert [
        item.key
        for item in result.frequencies
    ] == [
        "mensual",
        "trimestral",
        "anual",
    ]

    current = next(
        item
        for item
        in result.frequencies
        if item.is_current
    )

    assert (
        current.key
        == "trimestral"
    )


def test_current_frequency_is_added_when_tabs_missing():
    result = (
        BCRPFrequencyDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "mensuales/"
                "recurso-prueba"
            ),
            html="<html></html>",
        )
    )

    assert len(
        result.frequencies
    ) == 1

    assert (
        result.frequencies[0].key
        == "mensual"
    )

    assert (
        result.frequencies[0]
        .is_current
        is True
    )


def test_external_frequency_link_is_ignored():
    html = """
    <html>
        <body>
            <a
                href="https://example.com/anuales"
            >
                ANUALES
            </a>
        </body>
    </html>
    """

    result = (
        BCRPFrequencyDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "mensuales/"
                "recurso-prueba"
            ),
            html=html,
        )
    )

    assert [
        item.key
        for item in result.frequencies
    ] == [
        "mensual",
    ]


def test_invalid_host_is_rejected():
    with pytest.raises(
        BCRPError,
        match="BCRPData",
    ):
        (
            BCRPFrequencyDiscovery
            .parse_html(
                source_url=(
                    "https://example.com/"
                    "estadisticas/series/"
                    "mensuales/test"
                ),
                html="<html></html>",
            )
        )


def test_unknown_frequency_is_rejected():
    with pytest.raises(
        BCRPError,
        match="frecuencia",
    ):
        (
            BCRPFrequencyDiscovery
            .parse_html(
                source_url=(
                    "https://"
                    "estadisticas.bcrp.gob.pe/"
                    "estadisticas/series/"
                    "inventada/test"
                ),
                html="<html></html>",
            )
        )

ALL_NATIVE_FREQUENCIES_HTML = """
<html>
    <body>
        <a
            href="/estadisticas/series/diarias/recurso"
        >
            DIARIAS
        </a>

        <a
            href="/estadisticas/series/semanales/recurso"
        >
            SEMANALES
        </a>

        <a
            href="/estadisticas/series/mensuales/recurso"
        >
            MENSUALES
        </a>

        <a
            href="/estadisticas/series/trimestrales/recurso"
        >
            TRIMESTRALES
        </a>

        <a
            href="/estadisticas/series/anuales/recurso"
        >
            ANUALES
        </a>
    </body>
</html>
"""


def test_discovers_all_supported_native_frequencies():
    result = (
        BCRPFrequencyDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "diarias/recurso"
            ),
            html=(
                ALL_NATIVE_FREQUENCIES_HTML
            ),
        )
    )

    assert (
        result.current_frequency
        == "diaria"
    )

    assert [
        item.key
        for item
        in result.frequencies
    ] == [
        "diaria",
        "mensual",
        "trimestral",
        "anual",
    ]


def test_weekly_navigation_is_not_treated_as_supported_frequency():
    result = (
        BCRPFrequencyDiscovery
        .parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "mensuales/recurso"
            ),
            html=(
                ALL_NATIVE_FREQUENCIES_HTML
            ),
        )
    )

    keys = [
        item.key
        for item
        in result.frequencies
    ]

    assert (
        "semanal"
        not in keys
    )