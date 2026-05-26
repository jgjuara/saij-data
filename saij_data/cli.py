"""CLI publica para consultar SAIJ."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from saij_data.client import SaijClient
from saij_data.errors import SaijError
from saij_data.models import SearchQuery


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if not hasattr(args, "handler"):
        parser.print_help()
        return 0

    try:
        with SaijClient(include_raw=args.include_raw, retries=args.retries, timeout=args.timeout) as client:
            args.handler(client, args)
    except SaijError as exc:
        print(f"saij: {exc}", file=sys.stderr)
        return 1
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Consulta documentos del Sistema Argentino de Informacion Juridica.")
    parser.add_argument("--timeout", type=float, default=30.0, help="Timeout HTTP en segundos.")
    parser.add_argument("--retries", type=int, default=1, help="Reintentos basicos para errores transitorios.")
    parser.add_argument("--include-raw", action="store_true", help="Incluye la respuesta cruda en los modelos JSON.")

    subparsers = parser.add_subparsers(dest="command")

    search = subparsers.add_parser("search", help="Busca documentos.")
    _add_search_args(search)
    search.add_argument("--json", action="store_true", help="Emite JSON estructurado.")
    search.set_defaults(handler=_handle_search)

    get = subparsers.add_parser("get", help="Obtiene un documento por UUID.")
    get.add_argument("uuid", help="UUID/guid SAIJ.")
    get.add_argument("--json", action="store_true", help="Emite JSON estructurado.")
    get.set_defaults(handler=_handle_get)

    download = subparsers.add_parser("download", help="Escribe un documento JSON solo cuando se solicita.")
    download.add_argument("target", help="UUID/guid o numero de norma.")
    download.add_argument("--output", required=True, help="Archivo o directorio de salida.")
    _add_search_filter_args(download)
    download.set_defaults(handler=_handle_download)

    return parser


def _add_search_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--raw-query", help="Parametro r crudo de SAIJ.")
    parser.add_argument("--text", default="", help="Texto libre para parametro s.")
    parser.add_argument("--facet", action="append", default=[], help="Faceta SAIJ cruda. Repetible.")
    parser.add_argument("--offset", type=int, default=0, help="Offset de resultados.")
    parser.add_argument("--page-size", type=int, default=25, help="Cantidad de resultados.")
    parser.add_argument("--view-type", default="colapsada", help="Parametro v de SAIJ.")
    parser.add_argument("--sort-by", help="Parametro sortBy de SAIJ.")
    _add_search_filter_args(parser)


def _add_search_filter_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--numero-norma", type=int, help="Numero de norma.")
    parser.add_argument("--tipo-documento", help="Faceta Tipo de Documento.")
    parser.add_argument("--tipo-norma", help="Faceta Tipo de Documento/Legislacion.")
    parser.add_argument("--jurisdiccion", help="Faceta Jurisdiccion.")
    parser.add_argument("--estado", dest="estado_vigencia", help="Faceta Estado de Vigencia.")
    parser.add_argument("--fecha", help="Fecha de norma.")
    parser.add_argument("--anio", help="Anio de norma.")
    parser.add_argument("--tema", help="Faceta Tema.")
    parser.add_argument("--organismo", help="Faceta Organismo.")
    parser.add_argument("--publicacion", help="Faceta Publicacion.")
    parser.add_argument("--autor", help="Faceta Autor.")


def _handle_search(client: SaijClient, args: argparse.Namespace) -> None:
    response = client.search(_query_from_args(args))
    if args.json:
        print(response.model_dump_json(indent=2))
        return
    print(f"total_results={response.total_results} documents={len(response.documents)}")
    for document in response.documents:
        print(document.uuid or "<sin uuid>")


def _handle_get(client: SaijClient, args: argparse.Namespace) -> None:
    document = client.get_document(args.uuid)
    if args.json:
        print(document.model_dump_json(indent=2))
        return
    print(document.uuid or document.guid or args.uuid)


def _handle_download(client: SaijClient, args: argparse.Namespace) -> None:
    filters = _query_kwargs_from_args(args, include_transport=False)
    path = client.download_document(args.target, Path(args.output), **filters)
    print(str(path))


def _query_from_args(args: argparse.Namespace) -> SearchQuery:
    return SearchQuery(**_query_kwargs_from_args(args, include_transport=True))


def _query_kwargs_from_args(args: argparse.Namespace, *, include_transport: bool) -> dict[str, Any]:
    fields = [
        "numero_norma",
        "tipo_documento",
        "tipo_norma",
        "jurisdiccion",
        "estado_vigencia",
        "fecha",
        "anio",
        "tema",
        "organismo",
        "publicacion",
        "autor",
    ]
    kwargs = {field: getattr(args, field, None) for field in fields if getattr(args, field, None) is not None}
    if include_transport:
        kwargs.update(
            {
                "raw_query": args.raw_query,
                "text": args.text,
                "facets": args.facet,
                "offset": args.offset,
                "page_size": args.page_size,
                "view_type": args.view_type,
                "sort_by": args.sort_by,
            }
        )
    return kwargs


if __name__ == "__main__":
    raise SystemExit(main())
