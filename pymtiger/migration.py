"""Conversão optativa de tabelas e cenas 1.x para os esquemas 2."""
import csv
import json
from dataclasses import asdict, fields
from io import StringIO
from pathlib import Path
from urllib.parse import unquote

from .level import Item, asset
from .project_data import ProjectDocument, check_relative
from .table_data import TableDocument, open_csv_table


def import_csv(stream) -> TableDocument:
    """Lê uma tabela inteira, incluindo saltos de índice e células vazias."""
    channels, rows = open_csv_table(stream, allow_gaps=True)
    return TableDocument(channels, tuple(rows))


def export_csv(document: TableDocument) -> str:
    """Produz CSV compatível com LivePlot.read_table(..., allow_gaps=True)."""
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(("index", *document.channels))
    for index, values in document.rows:
        writer.writerow((index, *values))
    return output.getvalue()


def dumps_table(document: TableDocument) -> str:
    """Serializa o documento validado sem arredondar as amostras."""
    return json.dumps({"schema": "pymtiger.table", "version": 2,
                       "channels": document.channels, "rows": document.rows},
                      ensure_ascii=False, allow_nan=False)


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Campo repetido: {key}")
        result[key] = value
    return result


def _value(raw):
    if raw is None or type(raw) is float:
        return raw
    if type(raw) is int:
        try:
            number = float(raw)
        except OverflowError as exc:
            raise ValueError("Amostra fora do intervalo") from exc
        if number == raw:
            return number
    raise ValueError("Amostra incompatível com o formato de ponto flutuante")


def loads_table(text: str) -> TableDocument:
    """Aceita apenas o esquema de tabela 2 completo e sem campos ambíguos."""
    data = json.loads(text, object_pairs_hook=_unique_fields)
    if (not isinstance(data, dict) or set(data) != {"schema", "version", "channels", "rows"}
            or data["schema"] != "pymtiger.table" or type(data["version"]) is not int
            or data["version"] != 2):
        raise ValueError("Esquema ou versão de tabela incompatível")
    if not isinstance(data["channels"], list) or not isinstance(data["rows"], list):
        raise ValueError("Canais e linhas devem ser listas")
    rows = []
    for row in data["rows"]:
        if not isinstance(row, list) or len(row) != 2 or not isinstance(row[1], list):
            raise ValueError("Linha incompleta na tabela")
        rows.append((row[0], tuple(_value(v) for v in row[1])))
    return TableDocument(tuple(data["channels"]), tuple(rows))


def migrate_table(source, destination) -> TableDocument:
    """Converte CSV UTF-8 em um arquivo JSON novo, sem substituir arquivos."""
    with Path(source).open(encoding="utf-8", newline="") as stream:
        document = import_csv(stream)
    _write_new(destination, dumps_table(document))
    return document


def _write_new(destination, text):
    payload = text.encode("utf-8")
    with Path(destination).open("xb") as output:
        output.write(payload)


def _scene_document(rows, *, legacy):
    if not isinstance(rows, list):
        raise ValueError("A cena deve ser uma lista de itens")
    keys = {field.name for field in fields(Item)}
    items = []
    for row in rows:
        if (not isinstance(row, dict) or "name" not in row or row.keys() - keys
                or (not legacy and row.keys() != keys)):
            raise ValueError("Campos incompatíveis ou ausentes em item da cena")
        items.append(Item(**row))
    return ProjectDocument(items)


def import_scene(text: str) -> ProjectDocument:
    """Importa JSON do Studio 1.x aplicando os padrões de Item aos campos omitidos."""
    return _scene_document(json.loads(text, object_pairs_hook=_unique_fields), legacy=True)


def export_scene(document: ProjectDocument) -> str:
    """Gera a lista JSON aceita por pymtiger.level.read em 1.x."""
    return json.dumps([asdict(item) for item in document.items],
                      ensure_ascii=False, allow_nan=False)


def dumps_project(document: ProjectDocument) -> str:
    """Serializa a cena completa, sem incorporar arquivos externos."""
    return json.dumps({"schema": document.schema, "version": document.version,
                       "scene": [asdict(item) for item in document.items]},
                      ensure_ascii=False, allow_nan=False)


def loads_project(text: str) -> ProjectDocument:
    """Valida o formato do projeto e as referências sem acessar o disco."""
    data = json.loads(text, object_pairs_hook=_unique_fields)
    if (not isinstance(data, dict) or set(data) != {"schema", "version", "scene"}
            or data["schema"] != ProjectDocument.schema or type(data["version"]) is not int
            or data["version"] != ProjectDocument.version):
        raise ValueError("Esquema ou versão de projeto incompatível")
    return _scene_document(data["scene"], legacy=False)


def _check_gltf(root, path):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_fields)
    if not isinstance(data, dict):
        raise ValueError(f"glTF inválido: {path}")
    for key in ("buffers", "images"):
        entries = data.get(key, [])
        if not isinstance(entries, list):
            raise ValueError(f"Lista {key} inválida em {path}")
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get("uri", ""), str):
                raise ValueError(f"Referência glTF inválida em {path}")
            if "uri" in entry and not entry["uri"].startswith("data:"):
                name = unquote(entry["uri"], errors="strict")
                check_relative(name)
                asset(root, path.parent.relative_to(root) / name)


def _convert_scene(source, destination, decode, encode):
    source = Path(source).resolve()
    document = decode(source.read_text(encoding="utf-8-sig"))
    root = source.parent
    resources = document.resources
    if resources and Path(destination).parent.resolve() != root:
        raise ValueError("Grave na pasta da origem para preservar os caminhos dos recursos")
    for name in resources:
        path = asset(root, name)
        if path.suffix.lower() == ".gltf":
            _check_gltf(root, path)
    _write_new(destination, encode(document))
    return document


def migrate_scene(source, destination) -> ProjectDocument:
    """Converte cena 1.x em projeto 2 após conferir os recursos locais."""
    return _convert_scene(source, destination, import_scene, dumps_project)


def restore_scene(source, destination) -> ProjectDocument:
    """Cria uma nova cena 1.x a partir do projeto 2, conferindo os recursos."""
    return _convert_scene(source, destination, loads_project, export_scene)
