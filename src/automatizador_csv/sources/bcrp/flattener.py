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
            hierarchies,
            hierarchy_headers,
            promoted_hierarchy,
            promoted_category,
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
                    not in hierarchies
                ):
                    raise BCRPParseError(
                        "No existe jerarquía "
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
                            hierarchies[
                                code
                            ][0]
                        ),
                        hierarchy=(
                            hierarchies[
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
            hierarchy_headers=(
                hierarchy_headers
            ),
            promoted_hierarchy=(
                promoted_hierarchy
            ),
            promoted_category=(
                promoted_category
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

    MAX_HIERARCHY_LEVELS = 10

    HIERARCHY_HEADERS = (
        "Categoria",
        "Producto",
        "Subproducto",
        "Nivel 4",
        "Nivel 5",
        "Nivel 6",
        "Nivel 7",
        "Nivel 8",
        "Nivel 9",
        "Nivel 10",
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
        dict[str, tuple[str, ...]],
        tuple[str, ...],
        tuple[tuple[str, str], ...],
        str | None,
    ]:
        """
        Extrae una jerarquía BCRP desde el
        nombre oficial de cada serie.

        Regla DataX:

        - primer fragmento: título general;
        - segundo: Categoria;
        - tercero: Producto;
        - cuarto: Subproducto;
        - niveles siguientes: Nivel 4..10.

        Cada nivel posterior al título puede
        promoverse junto al título cuando TODAS
        las series seleccionadas tienen
        exactamente el mismo valor en ese nivel.
        Basta una diferencia real para conservar
        ese nivel como columna del aplanado.

        La redundancia se evalúa por serie, no
        por cantidad de filas temporales
        aplanadas.

        El separador estructural es únicamente
        ``" - "``.
        """

        series_by_code = {
            series.code: series
            for series
            in api_result.series
        }

        names: dict[str, str] = {}

        for code in api_result.requested_codes:
            series = series_by_code.get(code)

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
                    "no contiene un nombre válido."
                )

            names[code] = name

        clean_dataset_title: str | None = None

        if dataset_title is not None:
            clean_dataset_title = " ".join(
                dataset_title.split()
            ).strip()

            if not clean_dataset_title:
                raise BCRPParseError(
                    "El título del dataset "
                    "está vacío."
                )

        hierarchies: dict[
            str,
            tuple[str, ...],
        ] = {}

        title: str | None = None

        # Si conocemos el título oficial del dataset,
        # tiene prioridad para evitar interpretar un
        # guion interno del título como una subdivisión.
        if clean_dataset_title is not None:
            title = clean_dataset_title
            normalized_title = (
                cls._normalize_text(
                    clean_dataset_title
                )
            )

            for code in api_result.requested_codes:
                name = names[code]
                normalized_name = (
                    cls._normalize_text(name)
                )
                expected_prefix = (
                    normalized_title + " - "
                )

                if normalized_name.startswith(
                    expected_prefix
                ):
                    separator_index = len(
                        clean_dataset_title
                    )
                    remainder = name[
                        separator_index + 3:
                    ].strip()
                else:
                    remainder = name

                parts = tuple(
                    part.strip()
                    for part in remainder.split(
                        " - "
                    )
                    if part.strip()
                )

                if not parts:
                    raise BCRPParseError(
                        "No fue posible obtener "
                        "la categoría de la serie "
                        f"{code}."
                    )

                hierarchies[code] = parts

        else:
            split_names: dict[
                str,
                tuple[str, ...],
            ] = {}

            for code in api_result.requested_codes:
                parts = tuple(
                    part.strip()
                    for part in names[code].split(
                        " - "
                    )
                    if part.strip()
                )

                if len(parts) < 2:
                    raise BCRPParseError(
                        "Las series no comparten "
                        "un único título común y "
                        "no se proporcionó el título "
                        "del dataset. "
                        "El aplanado automático se "
                        "detiene para evitar una "
                        "interpretación incorrecta."
                    )

                split_names[code] = parts

            normalized_titles = {
                cls._normalize_text(parts[0])
                for parts in split_names.values()
            }

            if len(normalized_titles) != 1:
                raise BCRPParseError(
                    "Las series no comparten "
                    "un único título común y "
                    "no se proporcionó el título "
                    "del dataset. "
                    "El aplanado automático se "
                    "detiene para evitar una "
                    "interpretación incorrecta."
                )

            first_code = api_result.requested_codes[0]
            title = split_names[first_code][0]

            for code, parts in split_names.items():
                hierarchies[code] = parts[1:]

        assert title is not None

        max_depth = max(
            len(parts)
            for parts in hierarchies.values()
        )

        if max_depth > cls.MAX_HIERARCHY_LEVELS:
            raise BCRPParseError(
                "La jerarquía de la serie supera "
                f"el máximo de {cls.MAX_HIERARCHY_LEVELS} "
                "subdivisiones soportadas."
            )

        hierarchy_headers = (
            cls.HIERARCHY_HEADERS[:max_depth]
        )

        # Cada nivel se evalúa de forma independiente.
        # Un nivel solo se promueve cuando TODAS las
        # series seleccionadas lo contienen y su valor
        # normalizado es exactamente el mismo.
        first_code = api_result.requested_codes[0]
        promoted_hierarchy: list[tuple[str, str]] = []

        for index, header in enumerate(
            hierarchy_headers
        ):
            if not all(
                len(parts) > index
                for parts in hierarchies.values()
            ):
                continue

            normalized_values = {
                cls._normalize_text(parts[index])
                for parts in hierarchies.values()
            }

            if len(normalized_values) != 1:
                continue

            promoted_hierarchy.append(
                (
                    header,
                    hierarchies[first_code][index],
                )
            )

        promoted_category: str | None = None

        if (
            promoted_hierarchy
            and promoted_hierarchy[0][0]
            == "Categoria"
        ):
            promoted_category = (
                promoted_hierarchy[0][1]
            )

        return (
            title,
            hierarchies,
            hierarchy_headers,
            tuple(promoted_hierarchy),
            promoted_category,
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