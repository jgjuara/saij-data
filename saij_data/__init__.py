"""Cliente reutilizable para consultar documentos del SAIJ."""

from saij_data.client import AsyncSaijClient, SaijClient
from saij_data.errors import (
    SaijAmbiguousResultError,
    SaijError,
    SaijHTTPError,
    SaijNotFoundError,
    SaijParseError,
    SaijValidationError,
)
from saij_data.models import DocumentDetail, Facet, SearchDocument, SearchQuery, SearchResponse

__all__ = [
    "AsyncSaijClient",
    "DocumentDetail",
    "Facet",
    "SaijAmbiguousResultError",
    "SaijClient",
    "SaijError",
    "SaijHTTPError",
    "SaijNotFoundError",
    "SaijParseError",
    "SaijValidationError",
    "SearchDocument",
    "SearchQuery",
    "SearchResponse",
]
