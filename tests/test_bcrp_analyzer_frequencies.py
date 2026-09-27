from automatizador_csv.sources.bcrp.analyzer import (
    BCRPAnalyzer,
)


ANNUAL_HTML = """
<html>
    <body>
        <h1>
            Series Anuales (2 series)
        </h1>

        <h2>
            Índices fin de periodo
            (variación porcentual)
            - (2 series)
        </h2>

        <table>
            <thead>
                <tr>
                    <th></th>
                    <th>Código</th>
                    <th>Serie</th>
                    <th>Fecha Inicio</th>
                    <th>Fecha Fin</th>
                    <th>
                        Última Actualización
                    </th>
                </tr>
            </thead>

            <tbody>
                <tr>
                    <td></td>

                    <td>
                        <a
                            href="/estadisticas/series/anuales/resultados/PM05197PA/html"
                        >
                            PM05197PA
                        </a>
                    </td>

                    <td>
                        <a
                            href="/estadisticas/series/anuales/resultados/PM05197PA/html"
                        >
                            Índice de Precios
                            al Consumidor (IPC)
                        </a>
                    </td>

                    <td>1926</td>
                    <td>2025</td>
                    <td>14-05-2026</td>
                </tr>

                <tr>
                    <td></td>

                    <td>
                        <a
                            href="/estadisticas/series/anuales/resultados/PM05198PA/html"
                        >
                            PM05198PA
                        </a>
                    </td>

                    <td>
                        <a
                            href="/estadisticas/series/anuales/resultados/PM05198PA/html"
                        >
                            IPC sin Alimentos
                            y Energía
                        </a>
                    </td>

                    <td>2002</td>
                    <td>2025</td>
                    <td>14-05-2026</td>
                </tr>
            </tbody>
        </table>
    </body>
</html>
"""


MONTHLY_HTML = """
<html>
    <body>
        <h1>
            Series Mensuales (1 series)
        </h1>

        <h2>
            Tasas de interés
            - (1 series)
        </h2>

        <table>
            <tbody>
                <tr>
                    <td></td>

                    <td>
                        <a
                            href="/estadisticas/series/mensuales/resultados/PD31895MM/html"
                        >
                            PD31895MM
                        </a>
                    </td>

                    <td>
                        <a
                            href="/estadisticas/series/mensuales/resultados/PD31895MM/html"
                        >
                            Rendimiento del Bono
                        </a>
                    </td>

                    <td>May-2005</td>
                    <td>Ago-2026</td>
                    <td>04-09-2026</td>
                </tr>
            </tbody>
        </table>
    </body>
</html>
"""


def test_analyzer_accepts_annual_periods():
    dataset = (
        BCRPAnalyzer.parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "anuales/"
                "indices-fin-de-periodo-"
                "variacion-porcentual"
            ),
            html=ANNUAL_HTML,
        )
    )

    assert (
        dataset.frequency
        == "anual"
    )

    assert (
        dataset.series_count
        == 2
    )

    assert (
        dataset.dataset_name
        == (
            "Índices fin de periodo "
            "(variación porcentual)"
        )
    )

    assert (
        dataset.series[0]
        .start_period
        == "1926"
    )

    assert (
        dataset.series[0]
        .end_period
        == "2025"
    )


def test_analyzer_keeps_annual_periods_raw():
    dataset = (
        BCRPAnalyzer.parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "anuales/test"
            ),
            html=ANNUAL_HTML,
        )
    )

    assert [
        (
            series.start_period,
            series.end_period,
        )
        for series
        in dataset.series
    ] == [
        (
            "1926",
            "2025",
        ),
        (
            "2002",
            "2025",
        ),
    ]


def test_monthly_analyzer_still_works():
    dataset = (
        BCRPAnalyzer.parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "mensuales/test"
            ),
            html=MONTHLY_HTML,
        )
    )

    assert (
        dataset.frequency
        == "mensual"
    )

    assert (
        dataset.series_count
        == 1
    )

    assert (
        dataset.series[0]
        .start_period
        == "May-2005"
    )

    assert (
        dataset.series[0]
        .end_period
        == "Ago-2026"
    )

def test_analyzer_does_not_mix_nested_series_rows():
    html = """
    <html>
        <body>
            <h1>
                Series Anuales (2 series)
            </h1>

            <h2>
                Índices fin de periodo
                (variación porcentual)
                - (2 series)
            </h2>

            <table>
                <tr>
                    <td>
                        CONTENEDOR

                        <table>
                            <tr>
                                <td>
                                    <a
                                        href="/estadisticas/series/anuales/resultados/PM05197PA/html"
                                    >
                                        PM05197PA
                                    </a>
                                </td>

                                <td>
                                    Índice de Precios
                                    al Consumidor (IPC)
                                </td>

                                <td>1926</td>
                                <td>2025</td>
                                <td>14-05-2026</td>
                            </tr>

                            <tr>
                                <td>
                                    <a
                                        href="/estadisticas/series/anuales/resultados/PM05204PA/html"
                                    >
                                        PM05204PA
                                    </a>
                                </td>

                                <td>
                                    IPC Alimentos y Energía
                                    - Energía - Combustibles
                                </td>

                                <td>2002</td>
                                <td>2025</td>
                                <td>14-05-2026</td>
                            </tr>
                        </table>
                    </td>
                </tr>
            </table>
        </body>
    </html>
    """

    dataset = (
        BCRPAnalyzer.parse_html(
            source_url=(
                "https://"
                "estadisticas.bcrp.gob.pe/"
                "estadisticas/series/"
                "anuales/"
                "indices-fin-de-periodo-"
                "variacion-porcentual"
            ),
            html=html,
        )
    )

    assert (
        dataset.series_count
        == 2
    )

    first = dataset.series[0]

    assert first.code == "PM05197PA"

    assert first.name == (
        "Índice de Precios "
        "al Consumidor (IPC)"
    )

    assert (
        first.start_period
        == "1926"
    )

    assert (
        first.end_period
        == "2025"
    )

    second = dataset.series[1]

    assert (
        second.code
        == "PM05204PA"
    )

    assert second.name == (
        "IPC Alimentos y Energía "
        "- Energía - Combustibles"
    )