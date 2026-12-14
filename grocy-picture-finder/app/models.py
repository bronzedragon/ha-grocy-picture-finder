from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Candidate:
    image_url: str
    title: str
    brand: str = ""
    barcode: str = ""
    source: str = ""
    source_url: str = ""
    score: float = 0.0
    exact_barcode: bool = False

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ProductMatch:
    product_id: int
    product_name: str
    barcodes: list[str] = field(default_factory=list)
    candidates: list[Candidate] = field(default_factory=list)
    error: str = ""

    @property
    def best_candidate(self) -> Candidate | None:
        return self.candidates[0] if self.candidates else None

    def as_dict(self) -> dict[str, Any]:
        return {
            "product_id": self.product_id,
            "product_name": self.product_name,
            "barcodes": self.barcodes,
            "candidates": [candidate.as_dict() for candidate in self.candidates],
            "error": self.error,
        }
