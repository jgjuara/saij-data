"""Modelos publicos serializables para consultas SAIJ."""

from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from saij_data.errors import SaijValidationError


FacetPath = str


class TraceMetadata(BaseModel):
    """Trazabilidad minima de una consulta HTTP."""

    final_url: str
    params: dict[str, Any] = Field(default_factory=dict)
    status_code: int
    uuids: list[str] = Field(default_factory=list)
    raw_response: Any | None = None


class Facet(BaseModel):
    """Faceta devuelta o enviada a SAIJ."""

    model_config = ConfigDict(extra="allow")

    path: str | None = None
    label: str | None = None
    count: int | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class SearchDocument(BaseModel):
    """Documento resumido dentro de una respuesta de busqueda."""

    model_config = ConfigDict(extra="allow")

    uuid: str | None = None
    title: str | None = None
    document_abstract: Any | None = None
    document_abstract_raw: Any | None = None
    raw: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_raw(cls, raw: dict[str, Any]) -> "SearchDocument":
        abstract_raw = raw.get("documentAbstract")
        abstract = _parse_json_string(abstract_raw)
        return cls(
            uuid=raw.get("uuid") or raw.get("guid"),
            title=_first_text(raw, "title", "documentTitle", "titulo", "titulo-norma", "normaTitle"),
            document_abstract=abstract,
            document_abstract_raw=abstract_raw,
            raw=raw,
        )


class SearchResponse(BaseModel):
    """Respuesta estructurada de busqueda."""

    query: "SearchQuery"
    documents: list[SearchDocument] = Field(default_factory=list)
    facets: list[Facet] = Field(default_factory=list)
    total_results: int | None = None
    trace: TraceMetadata
    raw: dict[str, Any] | None = None

    @property
    def uuids(self) -> list[str]:
        return [doc.uuid for doc in self.documents if doc.uuid]


class DocumentDetail(BaseModel):
    """Documento completo obtenido desde view-document."""

    guid: str | None = None
    uuid: str | None = None
    document: dict[str, Any] = Field(default_factory=dict)
    data: dict[str, Any] = Field(default_factory=dict)
    trace: TraceMetadata
    raw: dict[str, Any] | None = None

    @classmethod
    def from_raw(cls, raw: dict[str, Any], trace: TraceMetadata) -> "DocumentDetail":
        data = raw.get("data") if isinstance(raw.get("data"), dict) else {}
        document = data.get("document") if isinstance(data.get("document"), dict) else {}
        metadata = document.get("metadata") if isinstance(document.get("metadata"), dict) else {}
        uuid = raw.get("guid") or metadata.get("uuid")
        return cls(guid=raw.get("guid"), uuid=uuid, document=document, data=data, trace=trace, raw=raw)


class SearchQuery(BaseModel):
    """Parametros de busqueda SAIJ con helpers tipados y escape a parametros crudos."""

    raw_query: str | None = Field(default=None, description="Parametro r de SAIJ.")
    text: str = Field(default="", description="Parametro s de texto libre.")
    facets: list[FacetPath] = Field(default_factory=list)
    offset: int = 0
    page_size: int = 25
    view_type: str = "colapsada"
    sort_by: str | None = None
    raw_params: dict[str, Any] = Field(default_factory=dict)

    numero_norma: int | str | None = None
    tipo_documento: str | None = None
    tipo_norma: str | None = None
    jurisdiccion: str | None = None
    estado_vigencia: str | None = None
    fecha: str | None = None
    anio: int | str | None = None
    tema: str | None = None
    organismo: str | None = None
    publicacion: str | None = None
    autor: str | None = None

    @model_validator(mode="after")
    def validate_query(self) -> "SearchQuery":
        if self.offset < 0:
            raise SaijValidationError("offset debe ser mayor o igual a 0.")
        if self.page_size <= 0:
            raise SaijValidationError("page_size debe ser mayor a 0.")
        if self.raw_query and self.numero_norma is not None:
            raise SaijValidationError("Use raw_query o numero_norma, no ambos.")
        return self

    def to_params(self) -> dict[str, Any]:
        """Convierte la consulta al contrato de parametros usado por SAIJ."""

        params: dict[str, Any] = {
            "r": self.raw_query or self._build_query_expression(),
            "o": self.offset,
            "p": self.page_size,
            "f": self._build_facet_param(),
            "s": self.text,
            "v": self.view_type,
        }
        if self.sort_by:
            params["sortBy"] = self.sort_by
        params.update(self.raw_params)
        return params

    def _build_query_expression(self) -> str:
        clauses: list[str] = []
        if self.numero_norma is not None:
            clauses.append(f"numero-norma:{self.numero_norma}")
        if self.fecha:
            clauses.append(f"fecha:{self.fecha}")
        if self.anio is not None:
            clauses.append(f"fecha:{self.anio}")
        return f"({' '.join(clauses)} )" if clauses else ""

    def _build_facet_param(self) -> str:
        facets = ["Total", *self.facets, *self._helper_facets()]
        seen: set[str] = set()
        unique = []
        for facet in facets:
            if facet and facet not in seen:
                seen.add(facet)
                unique.append(facet)
        return "|".join(unique)

    def _helper_facets(self) -> list[str]:
        facets: list[str] = []
        if self.tipo_documento:
            facets.append(f"Tipo de Documento/{self.tipo_documento}")
        if self.tipo_norma:
            facets.append(f"Tipo de Documento/Legislación/{self.tipo_norma}")
        if self.jurisdiccion:
            facets.append(f"Jurisdicción/{self.jurisdiccion}")
        if self.estado_vigencia:
            facets.append(f"Estado de Vigencia/{self.estado_vigencia}")
        if self.tema:
            facets.append(f"Tema/{self.tema}")
        if self.organismo:
            facets.append(f"Organismo/{self.organismo}")
        if self.publicacion:
            facets.append(f"Publicación/{self.publicacion}")
        if self.autor:
            facets.append(f"Autor/{self.autor}")
        return facets


OutputMode = Literal["json", "text"]


def _parse_json_string(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def _first_text(raw: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        value = raw.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return None
