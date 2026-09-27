from pydantic import (
    BaseModel,
    Field,
    model_validator,
)


class BCRPAnalyzeRequest(BaseModel):
    url: str = Field(
        min_length=1,
        description=(
            "URL general de BCRPData"
        ),
    )


class BCRPProcessRequest(BaseModel):
    url: str = Field(
        min_length=1,
        description=(
            "URL general de BCRPData"
        ),
    )

    start_period: str | None = None
    end_period: str | None = None

    # None = todas las series.
    # Lista = solamente las seleccionadas.
    series_codes: list[str] | None = None

    @model_validator(mode="after")
    def validate_request(self):
        has_start = (
            self.start_period is not None
        )

        has_end = (
            self.end_period is not None
        )

        if has_start != has_end:
            raise ValueError(
                "Debe indicar ambos períodos "
                "o dejar ambos vacíos."
            )

        if self.series_codes is not None:
            cleaned = [
                code.strip()
                for code in self.series_codes
                if code.strip()
            ]

            if not cleaned:
                raise ValueError(
                    "Debe seleccionar al menos "
                    "una serie."
                )

            if len(cleaned) != len(
                set(cleaned)
            ):
                raise ValueError(
                    "La selección contiene "
                    "códigos duplicados."
                )

            self.series_codes = cleaned

        return self