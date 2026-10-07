from pydantic import BaseModel, Field
from datetime import date
from decimal import Decimal


class BCRPSeries(BaseModel):
    code: str
    name: str
    start_period: str
    end_period: str
    last_update: str
    result_url: str


class BCRPDataset(BaseModel):
    source: str = "BCRP"
    frequency: str
    dataset_name: str
    series_count: int = Field(ge=1)
    source_url: str
    series: list[BCRPSeries]
    navigation_path: tuple[str, ...] = ()


class BCRPApiSeries(BaseModel):
    code: str
    name: str
    decimals: int | None = None


class BCRPApiPeriod(BaseModel):
    period: str
    values: dict[str, str | None]


class BCRPApiResult(BaseModel):
    source: str = "BCRP"
    requested_codes: list[str]
    batch_count: int = Field(ge=1)
    series_count: int = Field(ge=1)
    period_count: int = Field(ge=0)
    series: list[BCRPApiSeries]
    periods: list[BCRPApiPeriod]


class BCRPFlattenedRow(BaseModel):
    category: str
    hierarchy: tuple[str, ...] = ()
    date: date
    year: int
    month: int
    value: Decimal | None

    # Trazabilidad interna.
    series_code: str
    series_name: str
    original_period: str
    raw_value: str | None


class BCRPFlattenedDataset(BaseModel):
    source: str = "BCRP"
    title: str
    frequency: str
    hierarchy_headers: tuple[str, ...] = ()
    promoted_hierarchy: tuple[tuple[str, str], ...] = ()
    promoted_category: str | None = None
    row_count: int = Field(ge=0)
    rows: list[BCRPFlattenedRow]
