import json

from ..ingestion.indexer import DATA_PACK


def load_data(filename):
    path = DATA_PACK / "structured_data" / filename
    return json.loads(path.read_text(encoding="utf-8"))
