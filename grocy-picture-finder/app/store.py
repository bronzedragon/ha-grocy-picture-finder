from __future__ import annotations

import json
import secrets
import threading
from pathlib import Path
from typing import Any


class PersistentStore:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.RLock()
        self._data: dict[str, Any] = {
            "ignored_product_ids": [],
            "secret_key": secrets.token_hex(32),
        }
        self._load()

    def _load(self) -> None:
        with self._lock:
            if not self.path.exists():
                self._save()
                return
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self._data.update(loaded)
            except (OSError, json.JSONDecodeError):
                self._save()

    def _save(self) -> None:
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self._data, indent=2, sort_keys=True), encoding="utf-8")
        temp.replace(self.path)

    @property
    def secret_key(self) -> str:
        return str(self._data["secret_key"])

    def ignored(self) -> set[int]:
        with self._lock:
            return {int(value) for value in self._data.get("ignored_product_ids", [])}

    def ignore(self, product_id: int) -> None:
        with self._lock:
            values = self.ignored()
            values.add(int(product_id))
            self._data["ignored_product_ids"] = sorted(values)
            self._save()

    def restore(self, product_id: int) -> None:
        with self._lock:
            values = self.ignored()
            values.discard(int(product_id))
            self._data["ignored_product_ids"] = sorted(values)
            self._save()

    def restore_all(self) -> None:
        with self._lock:
            self._data["ignored_product_ids"] = []
            self._save()
