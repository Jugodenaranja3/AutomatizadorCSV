from pydantic import BaseModel, Field, model_validator


class BCRPAnalyzeRequest(BaseModel):
    url: str = Field(
        min_length=1,
        description="URL general de BCRPData",
    )


class BCRPProcessRequest(BaseModel):
    url: str = Field(
        min_length=1,
        description="URL general de BCRPData",
    )

    start_period: str | None = None
    end_period: str | None = None

    @model_validator(mode="after")
    def validate_period_range(self):
        has_start = self.start_period is not None
        has_end = self.end_period is not None

        if has_start != has_end:
            raise ValueError(
                "Debe indicar ambos períodos "
                "o dejar ambos vacíos."
            )

        return self
