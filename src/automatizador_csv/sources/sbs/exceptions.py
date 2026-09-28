class SBSError(Exception):
    """
    Error base de la fuente SBS.
    """


class SBSParseError(SBSError):
    """
    Error al interpretar un recurso
    estadístico oficial de SBS.
    """


class SBSDiscoveryError(SBSError):
    """
    Error al descubrir recursos
    estadísticos publicados por SBS.
    """


class SBSRequestError(SBSError):
    """
    Error de comunicación con SBS.
    """


class SBSDownloadError(SBSError):
    """
    Error durante la descarga o validación
    de un recurso estadístico SBS.
    """


class SBSPipelineError(SBSError):
    """
    Error durante la orquestación
    del pipeline estadístico SBS.
    """