import json
from pathlib import Path

from saij_data import cli
from saij_data.models import DocumentDetail, SearchDocument, SearchQuery, SearchResponse, TraceMetadata


class FakeClient:
    def __init__(self, *, include_raw=False, retries=1, timeout=30.0):
        self.include_raw = include_raw
        self.retries = retries
        self.timeout = timeout

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def search(self, query):
        assert isinstance(query, SearchQuery)
        assert query.numero_norma == 27742
        return SearchResponse(
            query=query,
            documents=[SearchDocument(uuid="abc", raw={"uuid": "abc"})],
            total_results=1,
            trace=TraceMetadata(final_url="https://example.test/busqueda", params=query.to_params(), status_code=200),
        )

    def get_document(self, uuid):
        assert uuid == "abc"
        return _detail()

    def download_document(self, target, output, **kwargs):
        assert target == "27742"
        assert kwargs["tipo_norma"] == "Ley"
        path = Path(output)
        path.write_text(_detail().model_dump_json(indent=2), encoding="utf-8")
        return path


def test_cli_search_outputs_valid_json(monkeypatch, capsys):
    monkeypatch.setattr(cli, "SaijClient", FakeClient)

    exit_code = cli.main(["search", "--numero-norma", "27742", "--json"])

    assert exit_code == 0
    output = json.loads(capsys.readouterr().out)
    assert output["documents"][0]["uuid"] == "abc"
    assert output["query"]["numero_norma"] == 27742


def test_cli_get_outputs_valid_json(monkeypatch, capsys):
    monkeypatch.setattr(cli, "SaijClient", FakeClient)

    exit_code = cli.main(["get", "abc", "--json"])

    assert exit_code == 0
    output = json.loads(capsys.readouterr().out)
    assert output["uuid"] == "abc"
    assert output["document"]["content"]["numero-norma"] == 27742


def test_cli_download_writes_only_when_requested(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "SaijClient", FakeClient)
    output = tmp_path / "ley.json"

    exit_code = cli.main(["download", "27742", "--tipo-norma", "Ley", "--output", str(output)])

    assert exit_code == 0
    assert capsys.readouterr().out.strip() == str(output)
    assert json.loads(output.read_text(encoding="utf-8"))["uuid"] == "abc"


def _detail():
    return DocumentDetail(
        guid="abc",
        uuid="abc",
        document={"content": {"numero-norma": 27742, "tipo-norma": {"codigo": "LEY"}}},
        data={"document": {"content": {"numero-norma": 27742, "tipo-norma": {"codigo": "LEY"}}}},
        trace=TraceMetadata(final_url="https://example.test/view-document?guid=abc", params={"guid": "abc"}, status_code=200),
    )
