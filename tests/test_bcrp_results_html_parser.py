from datetime import date

from automatizador_csv.sources.bcrp.results_html_parser import (
    BCRPDailyResultsParser,
)


HTML = """
D&iacute;a/Mes/A&ntilde;o,
"Tasas de interés - Tasa de Referencia de la Política Monetaria"
<br>
"13.Set.17","3.75"
<br>
"14.Set.17","3.75"
<br>
"15.Set.17","3.5"
<br>
"""


def test_build_url_uses_exact_daily_date():
    url = (
        BCRPDailyResultsParser
        .build_url(
            series_code="PD12301MD",
            target_date=date(
                2017,
                9,
                14,
            ),
        )
    )

    assert url == (
        "https://estadisticas.bcrp.gob.pe/"
        "estadisticas/series/diarias/"
        "resultados/PD12301MD/html/"
        "2017-09-14/2017-09-14/"
    )


def test_parser_extracts_exact_daily_value():
    value = (
        BCRPDailyResultsParser
        .parse_value(
            HTML,
            target_date=date(
                2017,
                9,
                14,
            ),
        )
    )

    assert value == "3.75"


def test_parser_returns_none_for_missing_value():
    html = (
        '"14.Set.17","n.d."<br>'
    )

    value = (
        BCRPDailyResultsParser
        .parse_value(
            html,
            target_date=date(
                2017,
                9,
                14,
            ),
        )
    )

    assert value is None