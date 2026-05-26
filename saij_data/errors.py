"""Errores tipados expuestos por la libreria SAIJ."""

from __future__ import annotations

from typing import Any


class SaijError(Exception):
    """Error base de la libreria SAIJ."""


class SaijHTTPError(SaijError):
    """Falla HTTP al consultar SAIJ."""

    def __init__(self, message: str, *, status_code: int | None = None, url: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.url = url


class SaijParseError(SaijError):
    """La respuesta de SAIJ no pudo interpretarse con el contrato esperado."""


class SaijNotFoundError(SaijError):
    """No se encontraron documentos para la consulta solicitada."""


class SaijAmbiguousResultError(SaijError):
    """La consulta devuelve mas de un documento y requiere desambiguacion."""

    def __init__(self, message: str, *, uuids: list[str]):
        super().__init__(message)
        self.uuids = uuids


class SaijValidationError(SaijError):
    """La consulta enviada por el usuario no es valida."""

    def __init__(self, message: str, *, details: Any | None = None):
        super().__init__(message)
        self.details = details
