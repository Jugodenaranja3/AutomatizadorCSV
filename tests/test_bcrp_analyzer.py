import pytest

from automatizador_csv.sources.bcrp.analyzer import BCRPAnalyzer
from automatizador_csv.sources.bcrp.exceptions import (
    InvalidBCRPUrlError,
)


SAMPLE_HTML = """
<html>
<head>
    <title>BCRP - Series mensuales</title>
</head>
<body>

<h1>Series Mensuales (2 series)</h1>

<h2>
Índice de precios Lima Metropolitana (índice Dic.2021 = 100)
- (2 series)
</h2>

<table>
    <tr>
        <th>Código</th>
        <th>Serie</th>
        <th>Fecha Inicio</th>
        <th>Fecha Fin</th>
        <th>Última Actualización</th>
    </tr>

    <tr>
        <td>
            <a href="/estadisticas/series/mensuales/resultados/PN38705PM/html">
                PN38705PM
            </a>
        </td>
        <td>Índice de Precios al Consumidor (IPC)</td>
        <td>Ene-1991</td>
        <td>Ago-2026</td>
        <td>15-09-2026</td>
    </tr>

    <tr>
        <td>
            <a href="/estadisticas/series/mensuales/resultados/PN38706PM/html">
                PN38706PM
            </a>
        </td>
        <td>IPC Sin Alimentos y Bebidas</td>
        <td>Ene-1992</td>
        <td>Ago-2026</td>
        <td>15-09-2026</td>
    </tr>
</table>

</body>
</html>
"""


URL = (
    "https://estadisticas.bcrp.gob.pe/"
    "estadisticas/series/mensuales/"
    "indice-de-precios-indice-dic-2021-100"
)


def test_parse_bcrp_dataset():
    result = BCRPAnalyzer.parse_html(
        url=URL,
        html=SAMPLE_HTML,
    )

    assert result.source == "BCRP"
    assert result.frequency == "mensual"
    assert result.series_count == 2

    assert result.dataset_name == (
        "Índice de precios Lima Metropolitana "
        "(índice Dic.2021 = 100)"
    )

    first = result.series[0]

    assert first.code == "PN38705PM"
    assert first.name == "Índice de Precios al Consumidor (IPC)"
    assert first.start_period == "Ene-1991"
    assert first.end_period == "Ago-2026"
    assert first.last_update == "15-09-2026"

    assert first.result_url.endswith(
        "/mensuales/resultados/PN38705PM/html"
    )


def test_rejects_non_bcrp_domain():
    with pytest.raises(InvalidBCRPUrlError):
        BCRPAnalyzer.validate_url(
            "https://example.com/estadisticas/series/mensuales/test"
        )


def test_rejects_fake_bcrp_domain():
    with pytest.raises(InvalidBCRPUrlError):
        BCRPAnalyzer.validate_url(
            "https://estadisticas.bcrp.gob.pe.evil.example/"
            "estadisticas/series/mensuales/test"
        )
def test_analyzer_does_not_mix_daily_datasets():
    html = """
    <html>
        <body>
            <h1>
                Tasas de interés
                (3 series)
            </h1>

            <h2>
                <a
                    href="/estadisticas/series/diarias/tasas-de-interes"
                >
                    Tasas de interés
                    - (2 series)
                </a>
            </h2>

            <table>
                <tr>
                    <th>Código</th>
                    <th>Serie</th>
                    <th>Fecha Inicio</th>
                    <th>Fecha Fin</th>
                    <th>Última Actualización</th>
                </tr>

                <tr>
                    <td>
                        <a
                            href="/estadisticas/series/diarias/resultados/PD00001DD/html"
                        >
                            PD00001DD
                        </a>
                    </td>
                    <td>Serie principal A</td>
                    <td>01-01-2000</td>
                    <td>30-09-2026</td>
                    <td>30-09-2026</td>
                </tr>

                <tr>
                    <td>
                        <a
                            href="/estadisticas/series/diarias/resultados/PD00002DD/html"
                        >
                            PD00002DD
                        </a>
                    </td>
                    <td>Serie principal B</td>
                    <td>01-01-2001</td>
                    <td>30-09-2026</td>
                    <td>30-09-2026</td>
                </tr>
            </table>

            <h2>
                <a
                    href="/estadisticas/series/diarias/tasas-compensatorias"
                >
                    Tasas compensatorias
                    - (1 series)
                </a>
            </h2>

            <table>
                <tr>
                    <th>Código</th>
                    <th>Serie</th>
                    <th>Fecha Inicio</th>
                    <th>Fecha Fin</th>
                    <th>Última Actualización</th>
                </tr>

                <tr>
                    <td>
                        <a
                            href="/estadisticas/series/diarias/resultados/PD00003DD/html"
                        >
                            PD00003DD
                        </a>
                    </td>
                    <td>Serie compensatoria</td>
                    <td>01-01-2010</td>
                    <td>30-09-2026</td>
                    <td>30-09-2026</td>
                </tr>
            </table>
        </body>
    </html>
    """

    url = (
        "https://estadisticas.bcrp.gob.pe/"
        "estadisticas/series/diarias/"
        "tasas-de-interes"
    )

    result = BCRPAnalyzer.parse_html(
        url=url,
        html=html,
    )

    assert result.dataset_name == (
        "Tasas de interés"
    )

    assert result.series_count == 2

    assert [
        series.code
        for series in result.series
    ] == [
        "PD00001DD",
        "PD00002DD",
    ]