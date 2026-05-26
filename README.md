# SAIJ Data

Librería Python y CLI para consultar documentos del Sistema Argentino de Información Jurídica (SAIJ) con modelos estructurados y serializables.

## Requisitos

- Python >= 3.10
- `uv`

## Instalación

```bash
uv sync
```

## Uso como librería

```python
from saij_data import SaijClient, SearchQuery

with SaijClient() as client:
    results = client.search(
        SearchQuery(
            numero_norma=27742,
            tipo_norma="Ley",
            jurisdiccion="Nacional",
            estado_vigencia="Vigente, de alcance general",
        )
    )

    print(results.model_dump_json(indent=2))
```

Obtener un documento por UUID:

```python
from saij_data import SaijClient

uuid = "123456789-0abc-defg-g28-67000scanyel"

with SaijClient() as client:
    document = client.get_document(uuid)
    print(document.model_dump())
```

Helper por número de norma, con error si no hay resultados o si hay más de uno:

```python
from saij_data import SaijClient

with SaijClient() as client:
    document = client.find_by_norm_number(27742, tipo_norma="Ley", jurisdiccion="Nacional")
```

También existe `AsyncSaijClient` con la misma interfaz principal para `search`, `get_document` y `find_by_norm_number`.

## CLI

Buscar con parámetros crudos de SAIJ:

```bash
uv run saij search --raw-query "(numero-norma:27742 )" \
  --facet "Tipo de Documento/Legislación/Ley" \
  --facet "Jurisdicción/Nacional" \
  --page-size 25 \
  --offset 0 \
  --json
```

Buscar con helpers tipados:

```bash
uv run saij search --numero-norma 27742 \
  --tipo-norma Ley \
  --jurisdiccion Nacional \
  --estado "Vigente, de alcance general" \
  --json
```

Obtener documento completo por UUID:

```bash
uv run saij get 123456789-0abc-defg-g28-67000scanyel --json
```

Escribir a disco solo de forma explícita:

```bash
uv run saij download 123456789-0abc-defg-g28-67000scanyel --output data/27742.json
```

## Contrato de modelos

Los resultados son modelos Pydantic v2 con `.model_dump()` y `.model_dump_json()`:

- `SearchQuery`
- `SearchResponse`
- `SearchDocument`
- `DocumentDetail`
- `Facet`
- `TraceMetadata`

Cada respuesta incluye trazabilidad mínima: URL final, parámetros enviados, código HTTP y UUIDs encontrados. Si se instancia el cliente con `include_raw=True`, también conserva la respuesta cruda.

## Errores públicos

- `SaijHTTPError`
- `SaijParseError`
- `SaijNotFoundError`
- `SaijAmbiguousResultError`
- `SaijValidationError`

## Desarrollo

```bash
uv run pytest
uv run python -m compileall saij_data
uv run saij --help
```
