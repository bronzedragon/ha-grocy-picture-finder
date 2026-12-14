from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from urllib.parse import quote

import requests

from grocy import GrocyClient
from models import Candidate


def _normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(character for character in value if not unicodedata.combining(character))
    value = value.casefold()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def _name_score(query: str, title: str, brand: str = "") -> float:
    query_norm = _normalize(query)
    candidate_norm = _normalize(f"{brand} {title}")
    title_norm = _normalize(title)
    if not query_norm or not candidate_norm:
        return 0.0
    sequence = max(
        SequenceMatcher(None, query_norm, candidate_norm).ratio(),
        SequenceMatcher(None, query_norm, title_norm).ratio(),
    )
    query_tokens = set(query_norm.split())
    candidate_tokens = set(candidate_norm.split())
    overlap = len(query_tokens & candidate_tokens) / max(1, len(query_tokens))
    containment = 1.0 if query_norm in candidate_norm or title_norm in query_norm else 0.0
    return min(1.0, 0.62 * sequence + 0.28 * overlap + 0.10 * containment)


class ProductImageFinder:
    def __init__(
        self,
        grocy: GrocyClient,
        contact: str,
        max_candidates: int,
        minimum_name_score: float,
        allow_name_search: bool,
    ):
        self.grocy = grocy
        self.max_candidates = max_candidates
        self.minimum_name_score = minimum_name_score
        self.allow_name_search = allow_name_search
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/json",
                "User-Agent": f"GrocyPictureFinder/0.1.0 ({contact or 'self-hosted'})",
            }
        )

    @staticmethod
    def _image_url(product: dict) -> str:
        return str(product.get("image_front_url") or product.get("image_url") or "").strip()

    def _from_grocy_lookup(self, barcode: str) -> Candidate | None:
        payload = self.grocy.external_barcode_lookup(barcode)
        if not payload:
            return None
        image_url = str(payload.get("__image_url") or payload.get("image_url") or "").strip()
        if not image_url:
            return None
        return Candidate(
            image_url=image_url,
            title=str(payload.get("name") or f"Barcode {barcode}"),
            brand=str(payload.get("brand") or ""),
            barcode=barcode,
            source="Grocy barcode lookup",
            score=1.0,
            exact_barcode=True,
        )

    def _from_off_barcode(self, barcode: str) -> Candidate | None:
        url = f"https://world.openfoodfacts.org/api/v2/product/{quote(barcode, safe='')}.json"
        params = {"fields": "code,product_name,brands,quantity,image_front_url,image_url"}
        try:
            response = self.session.get(url, params=params, timeout=20)
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError):
            return None
        if payload.get("status") != 1 or not isinstance(payload.get("product"), dict):
            return None
        product = payload["product"]
        image_url = self._image_url(product)
        if not image_url:
            return None
        title = str(product.get("product_name") or f"Barcode {barcode}")
        return Candidate(
            image_url=image_url,
            title=title,
            brand=str(product.get("brands") or ""),
            barcode=str(product.get("code") or barcode),
            source="Open Food Facts barcode",
            source_url=f"https://world.openfoodfacts.org/product/{quote(barcode, safe='')}",
            score=1.0,
            exact_barcode=True,
        )

    def _from_off_name(self, product_name: str) -> list[Candidate]:
        if not self.allow_name_search:
            return []
        url = "https://world.openfoodfacts.org/cgi/search.pl"
        params = {
            "search_terms": product_name,
            "search_simple": 1,
            "action": "process",
            "json": 1,
            "page_size": max(10, self.max_candidates * 3),
            "fields": "code,product_name,brands,quantity,image_front_url,image_url",
        }
        try:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError):
            return []
        candidates: list[Candidate] = []
        for product in payload.get("products", []):
            if not isinstance(product, dict):
                continue
            image_url = self._image_url(product)
            title = str(product.get("product_name") or "").strip()
            brand = str(product.get("brands") or "").strip()
            if not image_url or not title:
                continue
            score = _name_score(product_name, title, brand)
            if score < self.minimum_name_score:
                continue
            code = str(product.get("code") or "")
            candidates.append(
                Candidate(
                    image_url=image_url,
                    title=title,
                    brand=brand,
                    barcode=code,
                    source="Open Food Facts name search",
                    source_url=f"https://world.openfoodfacts.org/product/{quote(code, safe='')}" if code else "",
                    score=score,
                    exact_barcode=False,
                )
            )
        candidates.sort(key=lambda item: item.score, reverse=True)
        return candidates

    def find(self, product_name: str, barcodes: list[str]) -> list[Candidate]:
        candidates: list[Candidate] = []
        seen_urls: set[str] = set()
        for barcode in barcodes:
            barcode = barcode.strip()
            if not barcode:
                continue
            for candidate in (self._from_grocy_lookup(barcode), self._from_off_barcode(barcode)):
                if candidate and candidate.image_url not in seen_urls:
                    candidates.append(candidate)
                    seen_urls.add(candidate.image_url)
            if candidates:
                break
        if not any(candidate.exact_barcode for candidate in candidates):
            for candidate in self._from_off_name(product_name):
                if candidate.image_url not in seen_urls:
                    candidates.append(candidate)
                    seen_urls.add(candidate.image_url)
        candidates.sort(key=lambda item: (item.exact_barcode, item.score), reverse=True)
        return candidates[: self.max_candidates]
