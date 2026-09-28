from __future__ import annotations

from dataclasses import dataclass

from .excel_exporter import (
    SBSExcelExporter,
)
from .exceptions import (
    SBSPipelineError,
)
from .flattener import (
    SBSFlattener,
)
from .measure_table_excel_exporter import (
    SBSMeasureTableExcelExporter,
)
from .measure_table_flattener import (
    SBSMeasureTableFlattener,
)
from .measure_table_parser import (
    SBSMeasureTableParser,
)
from .parser import (
    SBSXlsParser,
)


@dataclass(frozen=True)
class SBSFamilyHandler:
    """
    Componentes necesarios para procesar
    una familia estructural SBS.

    parser:
        transforma el XLS oficial en un
        modelo estructurado.

    flattener:
        transforma ese modelo al formato
        largo correspondiente.

    exporter:
        genera el Excel respetando la
        estructura nativa de la familia.
    """

    family: str
    parser: object
    flattener: object
    exporter: object


class SBSFamilyRegistry:
    """
    Registro central de códigos SBS
    ya auditados y soportados.

    El resto del sistema no necesita
    conocer qué parser, flattener o
    exporter corresponde a cada código.

    Un código nuevo solo se incorpora
    después de auditar su estructura real.
    """

    HANDLERS = {
        "C-1216": SBSFamilyHandler(
            family="matrix_entity",
            parser=SBSXlsParser,
            flattener=SBSFlattener,
            exporter=SBSExcelExporter,
        ),
        "B-2311": SBSFamilyHandler(
            family="measure_table",
            parser=SBSMeasureTableParser,
            flattener=(
                SBSMeasureTableFlattener
            ),
            exporter=(
                SBSMeasureTableExcelExporter
            ),
        ),
    }

    @classmethod
    def resolve(
        cls,
        report_code: str,
    ) -> SBSFamilyHandler:
        code = (
            str(report_code)
            .strip()
            .upper()
        )

        if not code:
            raise SBSPipelineError(
                "El código del reporte SBS "
                "está vacío."
            )

        handler = (
            cls.HANDLERS.get(
                code
            )
        )

        if handler is None:
            raise SBSPipelineError(
                "El reporte SBS todavía "
                "no tiene una familia de "
                "procesamiento registrada: "
                f"{code}."
            )

        return handler