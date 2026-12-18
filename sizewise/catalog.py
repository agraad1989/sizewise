import json
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "catalog.json"


class Catalog:
    def __init__(self, path=DEFAULT_PATH):
        with open(path, encoding="utf-8") as f:
            self.data = json.load(f)

    def items(self, category):
        return self.data[category]

    def get(self, category, pn):
        for item in self.data[category]:
            if item["pn"] == pn:
                return item
        return None

    def search(self, category, **filters):
        out = []
        for item in self.data.get(category, []):
            if all(item.get(k) == v for k, v in filters.items()):
                out.append(item)
        return out
