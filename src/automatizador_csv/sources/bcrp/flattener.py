from __future__ import annotations

from decimal import (
    Decimal,
    InvalidOperation,
)

from .exceptions import BCRPParseError
from .models import (
    BCRPApiResult,
    BCRPFlattenedDataset,
    BCRPFlattenedRow,
)
from .time_normalizer import (
    BCRPTimeNormalizer,
)


class BCRPFlattener:
    """
    Convierte datasets BCRP desde formato
    ancho (wide) hacia formato largo (long).

    Frecuencias validadas actualmente:

    - diaria;
    - mensual;
    - trimestral;
    - anual.

    Mantiene trazabilidad mediante:

    - series_code;
    - series_name;
    - original_period;
    - raw_value.
    """

    MISSING_VALUES = {
        "",
        "n.d.",
        "n.d",
        "nd",
        "-",
        "n/a",
        "na",
        "null",
        "none",
    }

    @classmethod
    def flatten(
        cls,
        api_result: BCRPApiResult,
        *,
        frequency: str,
        dataset_title: str | None = None,
    ) -> BCRPFlattenedDataset:
        """
        Aplanador genérico BCRP.

        La estructura del aplanado es la misma
        independientemente de que el dataset
        sea mensual o anual.

        Lo que cambia es solamente la
        normalización temporal.
        """

        if not api_result.series:
            raise BCRPParseError(
                "No existen series para aplanar."
            )

        normalized_frequency = (
            frequency
            .strip()
            .casefold()
        )

        if normalized_frequency not in {
            "diaria",
            "mensual",
            "trimestral",
            "anual",
        }:
            raise BCRPParseError(
                "El aplanado todavía no "
                "soporta la frecuencia: "
                f"{frequency}."
            )

        (
            title,
            categories,
        ) = cls._extract_structure(
            api_result,
            dataset_title=(
                dataset_title
            ),
        )

        rows: list[
            BCRPFlattenedRow
        ] = []

        series_by_code = {
            series.code: series
            for series
            in api_result.series
        }

        ordered_periods = sorted(
            api_result.periods,
            key=lambda period: (
                BCRPTimeNormalizer
                .normalize(
                    period.period,
                    frequency=(
                        normalized_frequency
                    ),
                )
                .date
            ),
        )

        for period in ordered_periods:
            normalized_period = (
                BCRPTimeNormalizer
                .normalize(
                    period.period,
                    frequency=(
                        normalized_frequency
                    ),
                )
            )

            for code in (
                api_result.requested_codes
            ):
                if (
                    code
                    not in series_by_code
                ):
                    raise BCRPParseError(
                        "No existen metadatos "
                        f"para {code}."
                    )

                if (
                    code
                    not in categories
                ):
                    raise BCRPParseError(
                        "No existe categoría "
                        f"para {code}."
                    )

                series = (
                    series_by_code[
                        code
                    ]
                )

                raw_value = (
                    period.values.get(
                        code
                    )
                )

                try:
                    numeric_value = (
                        cls._parse_value(
                            raw_value
                        )
                    )
                except BCRPParseError as exc:
                    raise BCRPParseError(
                        f"{exc} "
                        f"Serie: {code}. "
                        f"Periodo: {period.period}."
                    ) from exc

                rows.append(
                    BCRPFlattenedRow(
                        category=(
                            categories[
                                code
                            ]
                        ),
                        date=(
                            normalized_period
                            .date
                        ),
                        year=(
                            normalized_period
                            .year
                        ),
                        month=(
                            normalized_period
                            .month
                        ),
                        value=(
                            numeric_value
                        ),
                        series_code=code,
                        series_name=(
                            series.name
                        ),
                        original_period=(
                            period.period
                        ),
                        raw_value=(
                            raw_value
                        ),
                    )
                )

        return BCRPFlattenedDataset(
            title=title,
            frequency=(
                normalized_frequency
            ),
            row_count=len(
                rows
            ),
            rows=rows,
        )

    @classmethod
    def flatten_monthly(
        cls,
        api_result: BCRPApiResult,
    ) -> BCRPFlattenedDataset:
        """
        Mantiene compatibilidad con
        el código mensual existente.
        """

        return cls.flatten(
            api_result,
            frequency="mensual",
        )

    @classmethod
    def flatten_annual(
        cls,
        api_result: BCRPApiResult,
        *,
        dataset_title: (
            str | None
        ) = None,
    ) -> BCRPFlattenedDataset:
        """
        Interfaz explícita para
        datasets anuales.
        """

        return cls.flatten(
            api_result,
            frequency="anual",
            dataset_title=(
                dataset_title
            ),
        )

    @classmethod
    def _extract_structure(
        cls,
        api_result: BCRPApiResult,
        *,
        dataset_title: (
            str | None
        ) = None,
    ) -> tuple[
        str,
        dict[str, str],
    ]:
        """
        Detecta:

        TITULO COMUN - CATEGORIA A
        TITULO COMUN - CATEGORIA B

        y produce:

        titulo:
            TITULO COMUN

        categorias:
            codigo1 -> CATEGORIA A
            codigo2 -> CATEGORIA B

        Si BCRP no entrega un prefijo común,
        pero conocemos el título del dataset,
        se conserva ese título y el nombre
        real de cada serie pasa a Categoria.

        Nunca inventa nombres.
        """

        series_by_code = {
            series.code: series
            for series
            in api_result.series
        }

        names: dict[
            str,
            str,
        ] = {}

        for code in (
            api_result.requested_codes
        ):
            series = (
                series_by_code.get(
                    code
                )
            )

            if series is None:
                raise BCRPParseError(
                    "No existen metadatos "
                    f"para {code}."
                )

            name = " ".join(
                series.name.split()
            ).strip()

            if not name:
                raise BCRPParseError(
                    f"La serie {code} "
                    "no contiene un "
                    "nombre válido."
                )

            names[code] = name

        split_names: dict[
            str,
            tuple[str, str],
        ] = {}

        all_have_separator = True

        for code in (
            api_result.requested_codes
        ):
            name = names[
                code
            ]

            parts = name.split(
                " - ",
                maxsplit=1,
            )

            if len(parts) != 2:
                all_have_separator = False
                break

            title = (
                parts[0]
                .strip()
            )

            category = (
                parts[1]
                .strip()
            )

            if (
                not title
                or not category
            ):
                all_have_separator = False
                break

            split_names[
                code
            ] = (
                title,
                category,
            )

        if all_have_separator:
            normalized_titles = {
                cls._normalize_text(
                    title
                )
                for (
                    title,
                    _,
                ) in (
                    split_names.values()
                )
            }

            if (
                len(
                    normalized_titles
                )
                == 1
            ):
                first_code = (
                    api_result
                    .requested_codes[
                        0
                    ]
                )

                title = (
                    split_names[
                        first_code
                    ][0]
                )

                categories = {
                    code: category
                    for (
                        code,
                        (
                            _,
                            category,
                        ),
                    ) in (
                        split_names
                        .items()
                    )
                }

                return (
                    title,
                    categories,
                )

        if dataset_title:
            clean_title = " ".join(
                dataset_title.split()
            ).strip()

            if not clean_title:
                raise BCRPParseError(
                    "El título del dataset "
                    "está vacío."
                )

            normalized_title = (
                cls._normalize_text(
                    clean_title
                )
            )

            categories: dict[
                str,
                str,
            ] = {}

            for code in (
                api_result
                .requested_codes
            ):
                name = names[
                    code
                ]

                normalized_name = (
                    cls._normalize_text(
                        name
                    )
                )

                expected_prefix = (
                    normalized_title
                    + " - "
                )

                if (
                    normalized_name
                    .startswith(
                        expected_prefix
                    )
                ):
                    separator_index = (
                        name.find(
                            " - "
                        )
                    )

                    if (
                        separator_index
                        != -1
                    ):
                        categories[
                            code
                        ] = (
                            name[
                                separator_index
                                + 3:
                            ]
                            .strip()
                        )

                    else:
                        categories[
                            code
                        ] = name

                else:
                    categories[
                        code
                    ] = name

            return (
                clean_title,
                categories,
            )

        raise BCRPParseError(
            "Las series no comparten "
            "un único título común y "
            "no se proporcionó el título "
            "del dataset. "
            "El aplanado automático se "
            "detiene para evitar una "
            "interpretación incorrecta."
        )

    @staticmethod
    def _normalize_text(
        value: str,
    ) -> str:
        return " ".join(
            value.split()
        ).casefold()

    @classmethod
    def _parse_value(
        cls,
        raw_value: (
            str | None
        ),
    ) -> Decimal | None:
        if raw_value is None:
            return None

        cleaned = str(
            raw_value
        ).strip()

        if (
            cleaned.casefold()
            in cls.MISSING_VALUES
        ):
            return None

        if (
            "," in cleaned
            and "." not in cleaned
        ):
            cleaned = (
                cleaned.replace(
                    ",",
                    ".",
                )
            )

        try:
            return Decimal(
                cleaned
            )

        except InvalidOperation as exc:
            raise BCRPParseError(
                "Se encontró un valor "
                "estadístico no reconocido: "
                f"{raw_value!r}"
            ) from exc