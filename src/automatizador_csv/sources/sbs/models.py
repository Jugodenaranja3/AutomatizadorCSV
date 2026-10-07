from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class SBSEntity:
    """
    Columna estadística real del reporte SBS.

    column_index conserva el índice original
    dentro del archivo XLS para trazabilidad.
    """

    column_index: int
    name: str
    is_total: bool


@dataclass(frozen=True)
class SBSObservation:
    """
    Una observación normalizada de la matriz SBS.

    Una celda de la matriz:

        sector × entidad

    se transforma en una observación.
    """

    sector: str
    entity: str
    value: Decimal | None

    is_total_sector: bool
    is_total_entity: bool


@dataclass(frozen=True)
class SBSReport:
    """
    Representación estructurada de un
    reporte estadístico SBS.
    """

    source: str

    report_code: str | None
    title: str

    report_date: date
    unit: str

    sheet_name: str

    entities: list[SBSEntity]
    observations: list[SBSObservation]

    notes: list[str]

    ignored_columns: list[int]

    source_path: str

    @property
    def entity_count(self) -> int:
        return len(
            self.entities
        )

    @property
    def observation_count(self) -> int:
        return len(
            self.observations
        )

    @property
    def missing_values(self) -> int:
        return sum(
            1
            for observation
            in self.observations
            if observation.value is None
        )


@dataclass(frozen=True)
class SBSPeriodResource:
    """
    Recurso XLS oficialmente publicado
    por SBS para un periodo concreto.
    """

    report_code: str

    year: int
    month: int
    month_name: str

    url: str
    filename: str

    @property
    def period(self) -> str:
        return (
            f"{self.year}-"
            f"{self.month:02d}"
        )


@dataclass(frozen=True)
class SBSDiscoveryResult:
    """
    Recursos realmente publicados
    en la página histórica SBS.
    """

    source: str

    report_code: str
    source_url: str

    resources: list[
        SBSPeriodResource
    ]

    navigation_path: tuple[str, ...] = ()

    @property
    def resource_count(self) -> int:
        return len(
            self.resources
        )

    @property
    def start_period(
        self,
    ) -> str | None:
        if not self.resources:
            return None

        return (
            self.resources[0]
            .period
        )

    @property
    def end_period(
        self,
    ) -> str | None:
        if not self.resources:
            return None

        return (
            self.resources[-1]
            .period
        )

    def find(
        self,
        *,
        year: int,
        month: int,
    ) -> SBSPeriodResource | None:
        for resource in (
            self.resources
        ):
            if (
                resource.year == year
                and
                resource.month == month
            ):
                return resource

        return None


@dataclass(frozen=True)
class SBSFlattenedRow:
    """
    Fila SBS en formato largo.

    Conserva las dimensiones nativas:

        sector_economico × entidad

    y la trazabilidad hacia el recurso
    oficial que originó el dato.
    """

    date: date
    year: int
    month: int

    sector_economico: str
    entity: str

    value: Decimal | None
    unit: str

    is_total_sector: bool
    is_total_entity: bool

    # Trazabilidad del reporte.
    report_code: str
    report_title: str
    sheet_name: str
    original_period: str

    # Trazabilidad del recurso oficial.
    resource_filename: str
    resource_url: str
    source_url: str


@dataclass(frozen=True)
class SBSFlattenedDataset:
    """
    Dataset SBS consolidado en formato largo.
    """

    source: str
    title: str
    frequency: str

    report_code: str
    source_url: str

    report_count: int
    resource_count: int
    row_count: int

    rows: list[
        SBSFlattenedRow
    ]

    @property
    def missing_values(self) -> int:
        return sum(
            1
            for row
            in self.rows
            if row.value is None
        )


# =========================================================
# Familia SBS: tabla jerárquica × medidas
#
# Validada inicialmente contra B-2311.
# =========================================================


@dataclass(frozen=True)
class SBSMeasure:
    """
    Medida estadística publicada como
    columna dentro de una tabla SBS.

    unit puede ser None cuando SBS no
    declara explícitamente una unidad
    separada para la medida.
    """

    column_index: int
    name: str
    unit: str | None


@dataclass(frozen=True)
class SBSMeasureObservation:
    """
    Observación long-format de una tabla
    jerárquica SBS.

    La jerarquía se conserva mediante:

        credit_type
        sector
        subsector

    category conserva siempre la etiqueta
    concreta de la fila original.

    source_indent conserva la indentación
    encontrada en el XLS como trazabilidad
    estructural adicional.
    """

    category: str
    category_level: str
    source_indent: int

    credit_type: str | None
    sector: str | None
    subsector: str | None

    measure: str
    value: Decimal | None
    unit: str | None

    is_total: bool


@dataclass(frozen=True)
class SBSMeasureTableReport:
    """
    Reporte SBS cuya estructura nativa es:

        jerarquía de categorías × medidas

    Ejemplo inicialmente validado:

        B-2311
    """

    source: str

    report_code: str | None
    title: str

    report_date: date
    report_unit: str

    sheet_name: str

    measures: list[SBSMeasure]
    observations: list[
        SBSMeasureObservation
    ]

    notes: list[str]

    source_path: str

    @property
    def measure_count(self) -> int:
        return len(
            self.measures
        )

    @property
    def observation_count(self) -> int:
        return len(
            self.observations
        )

    @property
    def missing_values(self) -> int:
        return sum(
            1
            for observation
            in self.observations
            if observation.value is None
        )

    @property
    def statistical_row_count(self) -> int:
        if not self.measures:
            return 0

        return (
            self.observation_count
            // self.measure_count
        )

@dataclass(frozen=True)
class SBSMeasureFlattenedRow:
    """
    Fila long-format de una tabla SBS
    jerárquica por medidas.

    Conserva:

        fecha
        categoría
        nivel jerárquico
        tipo de crédito
        sector
        subsector
        medida
        valor
        unidad

    además de la trazabilidad completa
    hacia el XLS oficial.
    """

    date: date
    year: int
    month: int

    category: str
    category_level: str
    source_indent: int

    credit_type: str | None
    sector: str | None
    subsector: str | None

    measure: str
    value: Decimal | None
    unit: str | None

    is_total: bool

    # Trazabilidad del reporte.
    report_code: str
    report_title: str
    sheet_name: str
    original_period: str

    # Trazabilidad del recurso oficial.
    resource_filename: str
    resource_url: str
    source_url: str


@dataclass(frozen=True)
class SBSMeasureFlattenedDataset:
    """
    Dataset SBS consolidado en formato largo
    para la familia:

        jerarquía × medidas
    """

    source: str
    title: str
    frequency: str

    report_code: str
    source_url: str

    report_count: int
    resource_count: int
    row_count: int

    rows: list[
        SBSMeasureFlattenedRow
    ]

    @property
    def missing_values(self) -> int:
        return sum(
            1
            for row
            in self.rows
            if row.value is None
        )