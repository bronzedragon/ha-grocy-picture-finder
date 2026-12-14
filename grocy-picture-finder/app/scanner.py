from __future__ import annotations

import logging
import threading
from collections import defaultdict
from datetime import datetime, timezone

from grocy import GrocyClient
from images import download_image, normalize_image
from models import ProductMatch
from providers import ProductImageFinder
from store import PersistentStore

LOGGER = logging.getLogger(__name__)


class PictureScanner:
    def __init__(
        self,
        grocy: GrocyClient,
        finder: ProductImageFinder,
        store: PersistentStore,
        image_size: int,
        jpeg_quality: int,
        allow_private_image_urls: bool,
        auto_upload_barcode_matches: bool,
    ):
        self.grocy = grocy
        self.finder = finder
        self.store = store
        self.image_size = image_size
        self.jpeg_quality = jpeg_quality
        self.allow_private_image_urls = allow_private_image_urls
        self.auto_upload_barcode_matches = auto_upload_barcode_matches
        self.lock = threading.RLock()
        self.matches: dict[int, ProductMatch] = {}
        self.last_scan: datetime | None = None
        self.last_error = ""
        self.scanning = False
        self.grocy_version = ""
        self.total_missing = 0

    def snapshot(self, include_ignored: bool = False) -> list[ProductMatch]:
        ignored = self.store.ignored()
        with self.lock:
            values = list(self.matches.values())
        if not include_ignored:
            values = [item for item in values if item.product_id not in ignored]
        return sorted(values, key=lambda item: item.product_name.casefold())

    def scan(self) -> None:
        with self.lock:
            if self.scanning:
                return
            self.scanning = True
            self.last_error = ""
        try:
            info = self.grocy.system_info()
            version = str(info.get("grocy_version") or info.get("version") or "connected")
            products = self.grocy.products()
            barcode_rows = self.grocy.product_barcodes()
            barcodes_by_product: dict[int, list[str]] = defaultdict(list)
            for row in barcode_rows:
                try:
                    product_id = int(row.get("product_id"))
                except (TypeError, ValueError):
                    continue
                barcode = str(row.get("barcode") or "").strip()
                if barcode:
                    barcodes_by_product[product_id].append(barcode)

            missing: list[dict] = []
            for product in products:
                picture = product.get("picture_file_name")
                active = str(product.get("active", "1")).lower() not in {"0", "false"}
                if active and not picture:
                    missing.append(product)

            new_matches: dict[int, ProductMatch] = {}
            for product in missing:
                product_id = int(product["id"])
                product_name = str(product.get("name") or f"Product {product_id}")
                item = ProductMatch(
                    product_id=product_id,
                    product_name=product_name,
                    barcodes=barcodes_by_product.get(product_id, []),
                )
                try:
                    item.candidates = self.finder.find(product_name, item.barcodes)
                    if (
                        self.auto_upload_barcode_matches
                        and item.best_candidate
                        and item.best_candidate.exact_barcode
                        and product_id not in self.store.ignored()
                    ):
                        self.upload(product_id, 0, item=item)
                        continue
                except Exception as exc:  # Keep scanning other products.
                    LOGGER.exception("Candidate search failed for product %s", product_id)
                    item.error = str(exc)
                new_matches[product_id] = item

            with self.lock:
                self.matches = new_matches
                self.total_missing = len(missing)
                self.grocy_version = version
                self.last_scan = datetime.now(timezone.utc)
        except Exception as exc:
            LOGGER.exception("Grocy picture scan failed")
            with self.lock:
                self.last_error = str(exc)
                self.last_scan = datetime.now(timezone.utc)
        finally:
            with self.lock:
                self.scanning = False

    def scan_async(self) -> bool:
        with self.lock:
            if self.scanning:
                return False
        threading.Thread(target=self.scan, name="picture-scan", daemon=True).start()
        return True

    def upload(self, product_id: int, candidate_index: int, item: ProductMatch | None = None) -> str:
        with self.lock:
            selected = item or self.matches.get(product_id)
            if selected is None:
                raise KeyError("Product is no longer in the missing-picture queue")
            if candidate_index < 0 or candidate_index >= len(selected.candidates):
                raise IndexError("Candidate does not exist")
            candidate = selected.candidates[candidate_index]
        raw = download_image(candidate.image_url, self.allow_private_image_urls)
        normalized = normalize_image(raw, self.image_size, self.jpeg_quality)
        filename = self.grocy.upload_product_picture(product_id, normalized)
        with self.lock:
            self.matches.pop(product_id, None)
        self.store.restore(product_id)
        return filename

    def upload_manual(self, product_id: int, image_url: str) -> str:
        with self.lock:
            if product_id not in self.matches:
                raise KeyError("Product is no longer in the missing-picture queue")
        raw = download_image(image_url, self.allow_private_image_urls)
        normalized = normalize_image(raw, self.image_size, self.jpeg_quality)
        filename = self.grocy.upload_product_picture(product_id, normalized)
        with self.lock:
            self.matches.pop(product_id, None)
        self.store.restore(product_id)
        return filename

    def ignore(self, product_id: int) -> None:
        self.store.ignore(product_id)

    def restore(self, product_id: int) -> None:
        self.store.restore(product_id)
