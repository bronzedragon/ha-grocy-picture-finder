from __future__ import annotations

import base64
import os
import secrets
from urllib.parse import quote

import requests


class GrocyError(RuntimeError):
    pass


class GrocyClient:
    def __init__(self, base_url: str, api_key: str, timeout: int = 20):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(
            {
                "GROCY-API-KEY": api_key,
                "Accept": "application/json",
                "User-Agent": "GrocyPictureFinder/0.1.0",
            }
        )

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        url = f"{self.base_url}/api/{path.lstrip('/')}"
        try:
            response = self.session.request(method, url, timeout=self.timeout, **kwargs)
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            detail = ""
            response = getattr(exc, "response", None)
            if response is not None:
                detail = response.text[:500]
            raise GrocyError(f"Grocy request failed: {method} {url}: {exc} {detail}".strip()) from exc

    def system_info(self) -> dict:
        return self._request("GET", "system/info").json()

    def products(self) -> list[dict]:
        return self._request("GET", "objects/products").json()

    def product_barcodes(self) -> list[dict]:
        return self._request("GET", "objects/product_barcodes").json()

    def external_barcode_lookup(self, barcode: str) -> dict | None:
        try:
            response = self._request("GET", f"stock/barcodes/external-lookup/{quote(barcode, safe='')}")
        except GrocyError:
            return None
        try:
            payload = response.json()
        except ValueError:
            return None
        return payload if isinstance(payload, dict) else None

    @staticmethod
    def _encoded_filename(filename: str) -> str:
        encoded = base64.b64encode(filename.encode("utf-8")).decode("ascii")
        return quote(encoded, safe="")

    @classmethod
    def unique_picture_filename(cls, product_id: int) -> str:
        # Avoid '/' and '+' in the standard Base64 path segment for reverse-proxy compatibility.
        for _ in range(100):
            filename = f"gpf_{product_id}_{secrets.token_hex(6)}.jpg"
            encoded = base64.b64encode(filename.encode("utf-8")).decode("ascii")
            if "/" not in encoded and "+" not in encoded:
                return filename
        return f"gpf_{product_id}_{os.urandom(12).hex()}.jpg"

    def upload_product_picture(self, product_id: int, image_bytes: bytes) -> str:
        filename = self.unique_picture_filename(product_id)
        encoded = self._encoded_filename(filename)
        upload_path = f"files/productpictures/{encoded}"
        self._request(
            "PUT",
            upload_path,
            data=image_bytes,
            headers={"Content-Type": "image/jpeg"},
        )
        try:
            self._request(
                "PUT",
                f"objects/products/{int(product_id)}",
                json={"picture_file_name": filename},
                headers={"Content-Type": "application/json"},
            )
        except Exception:
            try:
                self._request("DELETE", upload_path)
            except Exception:
                pass
            raise
        return filename
