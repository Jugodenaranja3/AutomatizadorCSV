from pydantic import (
    BaseModel,
    Field,
    model_validator,
)


class SBSProcessRequest(BaseModel):
    report_code: str = Field(
        min_length=1,
        description=(
            "Código del reporte SBS "
            "previamente auditado."
        ),
    )

    start_period: str = Field(
        min_length=1,
        description=(
            "Periodo inicial YYYY-MM."
        ),
    )

    end_period: str = Field(
        min_length=1,
        description=(
            "Periodo final YYYY-MM."
        ),
    )

    @model_validator(mode="after")
    def validate_request(self):
        self.report_code = (
            self.report_code
            .strip()
            .upper()
        )

        self.start_period = (
            self.start_period
            .strip()
        )

        self.end_period = (
            self.end_period
            .strip()
        )

        if not self.report_code:
            raise ValueError(
                "Debe indicar un código "
                "de reporte SBS."
            )

        if not self.start_period:
            raise ValueError(
                "Debe indicar el periodo "
                "inicial SBS."
            )

        if not self.end_period:
            raise ValueError(
                "Debe indicar el periodo "
                "final SBS."
            )

        return self