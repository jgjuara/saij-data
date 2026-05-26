"""Clientes sync y async para consultar SAIJ."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any

import httpx

from saij_data.errors import (
    SaijAmbiguousResultError,
    SaijHTTPError,
    SaijNotFoundError,
    SaijParseError,
)
from saij_data.models import DocumentDetail, Facet, SearchDocument, SearchQuery, SearchResponse, TraceMetadata
from saij_data.parsing import parse_response_payload


BASE_URL = "https://www.saij.gob.ar"
DEFAULT_USER_AGENT = "saij-data/0.1 (+https://www.saij.gob.ar)"


class SaijClient:
    """Cliente sincrono para busqueda y descarga de documentos SAIJ."""

    def __init__(
        self,
        *,
        base_url: str = BASE_URL,
        timeout: float = 30.0,
        retries: int = 1,
        include_raw: bool = False,
        transport: httpx.BaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self.include_raw = include_raw
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=timeout,
            headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json,text/html;q=0.9,*/*;q=0.8"},
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "SaijClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def search(self, query: SearchQuery | dict[str, Any] | None = None, **kwargs: Any) -> SearchResponse:
        search_query = _coerce_query(query, kwargs)
        payload, trace = self._get_json("/busqueda", search_query.to_params())
        return _parse_search_response(search_query, payload, trace, include_raw=self.include_raw)

    def get_document(self, uuid: str) -> DocumentDetail:
        payload, trace = self._get_json("/view-document", {"guid": uuid})
        detail = DocumentDetail.from_raw(payload, trace)
        detail.trace.uuids = [detail.uuid] if detail.uuid else []
        if not self.include_raw:
            detail.raw = None
            detail.trace.raw_response = None
        return detail

    def find_by_norm_number(self, number: int | str, **kwargs: Any) -> DocumentDetail:
        response = self.search(SearchQuery(numero_norma=number, **kwargs))
        if not response.uuids:
            raise SaijNotFoundError(f"No se encontraron documentos para numero-norma {number}.")
        if len(response.uuids) > 1:
            raise SaijAmbiguousResultError(
                f"La busqueda de numero-norma {number} devolvio {len(response.uuids)} documentos.",
                uuids=response.uuids,
            )
        return self.get_document(response.uuids[0])

    def download_document(self, uuid_or_number: str | int, output: str | Path, **kwargs: Any) -> Path:
        detail = _resolve_document(self, uuid_or_number, kwargs)
        output_path = Path(output)
        if output_path.exists() and output_path.is_dir():
            output_path = output_path / _default_filename(detail)
        if output_path.suffix.lower() != ".json":
            output_path = output_path.with_suffix(".json")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(detail.model_dump_json(indent=2), encoding="utf-8")
        return output_path

    def _get_json(self, path: str, params: dict[str, Any]) -> tuple[dict[str, Any], TraceMetadata]:
        response = self._request(path, params)
        payload = parse_response_payload(response.text)
        trace = TraceMetadata(
            final_url=str(response.url),
            params=params,
            status_code=response.status_code,
            raw_response=payload if self.include_raw else None,
        )
        return payload, trace

    def _request(self, path: str, params: dict[str, Any]) -> httpx.Response:
        last_error: httpx.RequestError | None = None
        for attempt in range(self.retries + 1):
            try:
                response = self._client.get(path, params=params)
            except httpx.RequestError as exc:
                last_error = exc
                if attempt < self.retries:
                    time.sleep(_retry_sleep(attempt))
                    continue
                raise SaijHTTPError(f"Error HTTP al consultar SAIJ: {exc}", url=str(exc.request.url)) from exc
            if response.status_code >= 500 and attempt < self.retries:
                time.sleep(_retry_sleep(attempt))
                continue
            if response.status_code >= 400:
                raise SaijHTTPError(
                    f"SAIJ respondio HTTP {response.status_code}.",
                    status_code=response.status_code,
                    url=str(response.url),
                )
            return response
        raise SaijHTTPError(f"Error HTTP al consultar SAIJ: {last_error}")


class AsyncSaijClient:
    """Cliente asincrono para busqueda y descarga de documentos SAIJ."""

    def __init__(
        self,
        *,
        base_url: str = BASE_URL,
        timeout: float = 30.0,
        retries: int = 1,
        include_raw: bool = False,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries
        self.include_raw = include_raw
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=timeout,
            headers={"User-Agent": DEFAULT_USER_AGENT, "Accept": "application/json,text/html;q=0.9,*/*;q=0.8"},
            transport=transport,
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "AsyncSaijClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    async def search(self, query: SearchQuery | dict[str, Any] | None = None, **kwargs: Any) -> SearchResponse:
        search_query = _coerce_query(query, kwargs)
        payload, trace = await self._get_json("/busqueda", search_query.to_params())
        return _parse_search_response(search_query, payload, trace, include_raw=self.include_raw)

    async def get_document(self, uuid: str) -> DocumentDetail:
        payload, trace = await self._get_json("/view-document", {"guid": uuid})
        detail = DocumentDetail.from_raw(payload, trace)
        detail.trace.uuids = [detail.uuid] if detail.uuid else []
        if not self.include_raw:
            detail.raw = None
            detail.trace.raw_response = None
        return detail

    async def find_by_norm_number(self, number: int | str, **kwargs: Any) -> DocumentDetail:
        response = await self.search(SearchQuery(numero_norma=number, **kwargs))
        if not response.uuids:
            raise SaijNotFoundError(f"No se encontraron documentos para numero-norma {number}.")
        if len(response.uuids) > 1:
            raise SaijAmbiguousResultError(
                f"La busqueda de numero-norma {number} devolvio {len(response.uuids)} documentos.",
                uuids=response.uuids,
            )
        return await self.get_document(response.uuids[0])

    async def _get_json(self, path: str, params: dict[str, Any]) -> tuple[dict[str, Any], TraceMetadata]:
        response = await self._request(path, params)
        payload = parse_response_payload(response.text)
        trace = TraceMetadata(
            final_url=str(response.url),
            params=params,
            status_code=response.status_code,
            raw_response=payload if self.include_raw else None,
        )
        return payload, trace

    async def _request(self, path: str, params: dict[str, Any]) -> httpx.Response:
        last_error: httpx.RequestError | None = None
        for attempt in range(self.retries + 1):
            try:
                response = await self._client.get(path, params=params)
            except httpx.RequestError as exc:
                last_error = exc
                if attempt < self.retries:
                    await asyncio.sleep(_retry_sleep(attempt))
                    continue
                raise SaijHTTPError(f"Error HTTP al consultar SAIJ: {exc}", url=str(exc.request.url)) from exc
            if response.status_code >= 500 and attempt < self.retries:
                await asyncio.sleep(_retry_sleep(attempt))
                continue
            if response.status_code >= 400:
                raise SaijHTTPError(
                    f"SAIJ respondio HTTP {response.status_code}.",
                    status_code=response.status_code,
                    url=str(response.url),
                )
            return response
        raise SaijHTTPError(f"Error HTTP al consultar SAIJ: {last_error}")


def _parse_search_response(
    query: SearchQuery,
    payload: dict[str, Any],
    trace: TraceMetadata,
    *,
    include_raw: bool,
) -> SearchResponse:
    search_results = _extract_search_results(payload)
    raw_documents = search_results.get("documentResultList") or []
    if not isinstance(raw_documents, list):
        raise SaijParseError("searchResults.documentResultList no es una lista.")
    documents = [SearchDocument.from_raw(item) for item in raw_documents if isinstance(item, dict)]
    facets = _extract_facets(search_results)
    trace.uuids = [doc.uuid for doc in documents if doc.uuid]
    return SearchResponse(
        query=query,
        documents=documents,
        facets=facets,
        total_results=_extract_total(search_results),
        trace=trace,
        raw=payload if include_raw else None,
    )


def _extract_search_results(payload: dict[str, Any]) -> dict[str, Any]:
    search_results = payload.get("searchResults")
    if isinstance(search_results, dict):
        return search_results
    query_data = payload.get("queryObjectData")
    if isinstance(query_data, dict) and isinstance(query_data.get("searchResults"), dict):
        return query_data["searchResults"]
    raise SaijParseError("La respuesta no contiene searchResults.")


def _extract_facets(search_results: dict[str, Any]) -> list[Facet]:
    raw_facets = (
        search_results.get("facetResultList")
        or search_results.get("facetList")
        or search_results.get("facets")
        or []
    )
    if isinstance(raw_facets, dict):
        raw_facets = raw_facets.get("facet") or raw_facets.get("items") or []
    if not isinstance(raw_facets, list):
        return []
    facets = []
    for item in raw_facets:
        if not isinstance(item, dict):
            continue
        facets.append(
            Facet(
                path=item.get("path") or item.get("value") or item.get("name"),
                label=item.get("label") or item.get("text") or item.get("name"),
                count=item.get("count") if isinstance(item.get("count"), int) else None,
                raw=item,
            )
        )
    return facets


def _extract_total(search_results: dict[str, Any]) -> int | None:
    total = search_results.get("totalSearchResults") or search_results.get("totalResults")
    return total if isinstance(total, int) else None


def _coerce_query(query: SearchQuery | dict[str, Any] | None, kwargs: dict[str, Any]) -> SearchQuery:
    if isinstance(query, SearchQuery):
        if kwargs:
            data = query.model_dump()
            data.update(kwargs)
            return SearchQuery(**data)
        return query
    if isinstance(query, dict):
        data = {**query, **kwargs}
        return SearchQuery(**data)
    return SearchQuery(**kwargs)


def _resolve_document(client: SaijClient, uuid_or_number: str | int, kwargs: dict[str, Any]) -> DocumentDetail:
    target = str(uuid_or_number)
    if target.isdigit():
        return client.find_by_norm_number(target, **kwargs)
    return client.get_document(target)


def _default_filename(detail: DocumentDetail) -> str:
    content = detail.document.get("content") if isinstance(detail.document.get("content"), dict) else {}
    numero = content.get("numero-norma") or detail.uuid or "documento"
    tipo = content.get("tipo-norma") if isinstance(content.get("tipo-norma"), dict) else {}
    tipo_codigo = tipo.get("codigo", "saij").lower()
    fecha = str(content.get("fecha", "")).replace("-", "")
    parts = [str(numero), tipo_codigo]
    if fecha:
        parts.append(fecha)
    return "-".join(parts) + ".json"


def _retry_sleep(attempt: int) -> float:
    return min(0.25 * (attempt + 1), 1.0)
