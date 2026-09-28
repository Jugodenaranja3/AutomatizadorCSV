from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

import httpx

from .exceptions import (
    SBSDownloadError,
    SBSRequestError,
)
from .models import (
    SBSPeriodResource,
)


class SBSResourceDownloader:
    """
    Descarga archivos XLS descubiertos
    previamente desde la fuente oficial SBS.

    No construye URLs ni decide qué periodos
    existen: esa responsabilidad pertenece
    a SBSResourceDiscovery.
    """

    # Firma OLE/Compound File usada por
    # los XLS binarios clásicos de Excel.
    OLE_SIGNATURE = bytes.fromhex(
        "D0CF11E0A1B11AE1"
    )

    def __init__(
        self,
        timeout_seconds: float = 60.0,
        transport: (
            httpx.AsyncBaseTransport
            | None
        ) = None,
    ) -> None:
        self.timeout_seconds = (
            timeout_seconds
        )
        self.transport = transport

    async def download(
        self,
        resource: SBSPeriodResource,
        destination_dir: str | Path,
        *,
        overwrite: bool = False,
    ) -> Path:
        """
        Descarga un XLS oficial y retorna
        la ruta local resultante.

        Se valida:

        - dominio oficial SBS;
        - extensión .xls;
        - respuesta HTTP correcta;
        - contenido XLS binario real;
        - protección contra sobrescritura.
        """

        self._validate_resource(
            resource
        )

        destination_directory = (
            Path(destination_dir)
        )

        destination_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        destination_path = (
            destination_directory
            / resource.filename
        )

        if (
            destination_path.exists()
            and
            not overwrite
        ):
            raise SBSDownloadError(
                "El archivo SBS ya existe "
                "en el destino: "
                f"{destination_path}"
            )

        try:
            async with httpx.AsyncClient(
                timeout=(
                    self.timeout_seconds
                ),
                follow_redirects=True,
                transport=self.transport,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 "
                        "(compatible; "
                        "AutomatizadorCSV/0.1; "
                        "SBS resource downloader)"
                    ),
                },
            ) as client:
                response = await client.get(
                    resource.url
                )

                response.raise_for_status()

        except httpx.HTTPError as exc:
            raise SBSRequestError(
                "No fue posible descargar "
                "el archivo estadístico SBS: "
                f"{exc}"
            ) from exc

        content = response.content

        self._validate_content(
            content=content,
            resource=resource,
        )

        temporary_path = (
            destination_path.with_suffix(
                destination_path.suffix
                + ".tmp"
            )
        )

        try:
            temporary_path.write_bytes(
                content
            )

            temporary_path.replace(
                destination_path
            )

        except OSError as exc:
            try:
                if temporary_path.exists():
                    temporary_path.unlink()
            except OSError:
                pass

            raise SBSDownloadError(
                "No fue posible guardar "
                "el archivo SBS descargado: "
                f"{destination_path}"
            ) from exc

        return destination_path

    @classmethod
    def _validate_resource(
        cls,
        resource: SBSPeriodResource,
    ) -> None:
        parsed = urlparse(
            resource.url
        )

        if (
            parsed.scheme
            not in {
                "http",
                "https",
            }
        ):
            raise SBSDownloadError(
                "El recurso SBS debe usar "
                "HTTP o HTTPS."
            )

        if not cls._is_sbs_host(
            parsed.hostname
        ):
            raise SBSDownloadError(
                "El recurso no pertenece "
                "al dominio oficial SBS."
            )

        if (
            Path(resource.filename)
            .suffix
            .casefold()
            != ".xls"
        ):
            raise SBSDownloadError(
                "El recurso SBS descubierto "
                "no tiene extensión .xls."
            )

        if (
            not parsed.path
            .casefold()
            .endswith(".xls")
        ):
            raise SBSDownloadError(
                "La URL del recurso SBS "
                "no apunta a un archivo .xls."
            )

    @classmethod
    def _validate_content(
        cls,
        *,
        content: bytes,
        resource: SBSPeriodResource,
    ) -> None:
        if not content:
            raise SBSDownloadError(
                "SBS devolvió un archivo vacío "
                f"para {resource.period}."
            )

        if (
            len(content)
            < len(
                cls.OLE_SIGNATURE
            )
        ):
            raise SBSDownloadError(
                "El contenido descargado de SBS "
                "es demasiado pequeño para ser "
                "un XLS válido."
            )

        if not content.startswith(
            cls.OLE_SIGNATURE
        ):
            raise SBSDownloadError(
                "SBS no devolvió un XLS binario "
                "válido. Se evita guardar "
                "posiblemente una página HTML "
                "o una respuesta inesperada."
            )

    @staticmethod
    def _is_sbs_host(
        hostname: str | None,
    ) -> bool:
        if not hostname:
            return False

        normalized = (
            hostname
            .strip()
            .casefold()
        )

        return (
            normalized
            == "sbs.gob.pe"
            or
            normalized.endswith(
                ".sbs.gob.pe"
            )
        )