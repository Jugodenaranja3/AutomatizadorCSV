class BCRPError(Exception):
    """Error base relacionado con BCRPData."""


class InvalidBCRPUrlError(BCRPError):
    """La URL proporcionada no corresponde a una página soportada de BCRPData."""


class BCRPRequestError(BCRPError):
    """No fue posible consultar BCRPData."""


class BCRPParseError(BCRPError):
    """La página fue obtenida, pero su estructura no pudo interpretarse."""


class BCRPApiError(BCRPError):
    """Error relacionado con una consulta a la API oficial de BCRPData."""


class BCRPApiResponseError(BCRPApiError):
    """La API respondió, pero el contenido recibido no cumple el contrato esperado."""
