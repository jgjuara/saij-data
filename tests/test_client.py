import json

import httpx
import pytest

from saij_data import SaijClient, SearchQuery
from saij_data.errors import (
    SaijAmbiguousResultError,
    SaijHTTPError,
    SaijNotFoundError,
    SaijParseError,
)


def test_search_query_builds_saij_params_for_ley_27742():
    query = SearchQuery(
        raw_query="(numero-norma:27742 )",
        facets=["Tipo de Documento/Legislación/Ley", "Jurisdicción/Nacional"],
        page_size=25,
        offset=0,
    )

    assert query.to_params() == {
        "r": "(numero-norma:27742 )",
        "o": 0,
        "p": 25,
        "f": "Total|Tipo de Documento/Legislación/Ley|Jurisdicción/Nacional",
        "s": "",
        "v": "colapsada",
    }


def test_search_query_builds_typed_helper_facets():
    query = SearchQuery(
        numero_norma=27742,
        tipo_norma="Ley",
        jurisdiccion="Nacional",
        estado_vigencia="Vigente, de alcance general",
    )

    params = query.to_params()

    assert params["r"] == "(numero-norma:27742 )"
    assert params["f"] == (
        "Total|Tipo de Documento/Legislación/Ley|Jurisdicción/Nacional|"
        "Estado de Vigencia/Vigente, de alcance general"
    )


def test_search_parses_document_results_and_document_abstract():
    payload = {
        "searchResults": {
            "totalSearchResults": 1,
            "documentResultList": [
                {
                    "uuid": "123456789-0abc-defg-g28-67000scanyel",
                    "title": "Ley 27742",
                    "documentAbstract": "{\"numero-norma\": 27742}",
                }
            ],
            "facetResultList": [{"name": "Jurisdicción/Nacional", "count": 1}],
        }
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/busqueda"
        assert request.url.params["r"] == "(numero-norma:27742 )"
        return httpx.Response(200, json=payload, request=request)

    transport = httpx.MockTransport(handler)

    with SaijClient(base_url="https://example.test", transport=transport) as client:
        response = client.search(SearchQuery(numero_norma=27742))

    assert response.total_results == 1
    assert response.uuids == ["123456789-0abc-defg-g28-67000scanyel"]
    assert response.documents[0].document_abstract == {"numero-norma": 27742}
    assert response.facets[0].path == "Jurisdicción/Nacional"
    assert response.trace.status_code == 200


def test_search_parses_embedded_json():
    html = """
    <html><script>
    window.__SAIJ__ = {"searchResults":{"totalSearchResults":1,"documentResultList":[{"uuid":"abc"}]}};
    </script></html>
    """

    transport = httpx.MockTransport(lambda request: httpx.Response(200, text=html, request=request))

    with SaijClient(base_url="https://example.test", transport=transport) as client:
        response = client.search(SearchQuery(numero_norma=1))

    assert response.uuids == ["abc"]


def test_get_document_parses_view_document_data_string():
    inner = {
        "document": {
            "metadata": {"uuid": "abc"},
            "content": {"numero-norma": 27742, "tipo-norma": {"codigo": "LEY"}},
        }
    }
    payload = {"guid": "abc", "data": json.dumps(inner)}
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=payload, request=request))

    with SaijClient(base_url="https://example.test", transport=transport) as client:
        detail = client.get_document("abc")

    assert detail.uuid == "abc"
    assert detail.document["content"]["numero-norma"] == 27742
    assert detail.trace.uuids == ["abc"]


def test_http_403_raises_typed_error():
    transport = httpx.MockTransport(lambda request: httpx.Response(403, text="forbidden", request=request))

    with SaijClient(base_url="https://example.test", transport=transport) as client:
        with pytest.raises(SaijHTTPError) as excinfo:
            client.search(SearchQuery(numero_norma=1))

    assert excinfo.value.status_code == 403


def test_invalid_json_raises_parse_error():
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text="not json", request=request))

    with SaijClient(base_url="https://example.test", transport=transport) as client:
        with pytest.raises(SaijParseError):
            client.search(SearchQuery(numero_norma=1))


def test_find_by_norm_number_raises_not_found():
    payload = {"searchResults": {"totalSearchResults": 0, "documentResultList": []}}
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=payload, request=request))

    with SaijClient(base_url="https://example.test", transport=transport) as client:
        with pytest.raises(SaijNotFoundError):
            client.find_by_norm_number(999)


def test_find_by_norm_number_raises_ambiguous_result():
    payload = {
        "searchResults": {
            "totalSearchResults": 2,
            "documentResultList": [{"uuid": "abc"}, {"uuid": "def"}],
        }
    }
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=payload, request=request))

    with SaijClient(base_url="https://example.test", transport=transport) as client:
        with pytest.raises(SaijAmbiguousResultError) as excinfo:
            client.find_by_norm_number(1)

    assert excinfo.value.uuids == ["abc", "def"]
