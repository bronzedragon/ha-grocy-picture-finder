from __future__ import annotations

import io
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import requests
from PIL import Image, ImageOps, UnidentifiedImageError


class ImageDownloadError(RuntimeError):
    pass


def _is_public_hostname(hostname: str) -> bool:
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(hostname, None)}
    except socket.gaierror as exc:
        raise ImageDownloadError(f"Unable to resolve image host: {hostname}") from exc
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            return False
    return True


def _validate_url(url: str, allow_private: bool) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ImageDownloadError("Image URL must use HTTP or HTTPS")
    if not allow_private and not _is_public_hostname(parsed.hostname):
        raise ImageDownloadError("Private or local image URLs are disabled")


def download_image(url: str, allow_private: bool, max_bytes: int = 12 * 1024 * 1024) -> bytes:
    current_url = url
    session = requests.Session()
    session.headers.update({"User-Agent": "GrocyPictureFinder/0.1.0", "Accept": "image/*"})
    for _ in range(5):
        _validate_url(current_url, allow_private)
        try:
            response = session.get(current_url, stream=True, timeout=30, allow_redirects=False)
        except requests.RequestException as exc:
            raise ImageDownloadError(f"Image download failed: {exc}") from exc
        if response.is_redirect or response.is_permanent_redirect:
            location = response.headers.get("Location")
            if not location:
                raise ImageDownloadError("Image server returned an empty redirect")
            current_url = urljoin(current_url, location)
            continue
        try:
            response.raise_for_status()
        except requests.RequestException as exc:
            raise ImageDownloadError(f"Image server returned {response.status_code}") from exc
        content_type = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
        if content_type and not content_type.startswith("image/"):
            raise ImageDownloadError(f"URL returned {content_type}, not an image")
        data = bytearray()
        for chunk in response.iter_content(64 * 1024):
            if not chunk:
                continue
            data.extend(chunk)
            if len(data) > max_bytes:
                raise ImageDownloadError("Image exceeds the 12 MB download limit")
        if not data:
            raise ImageDownloadError("Downloaded image was empty")
        return bytes(data)
    raise ImageDownloadError("Too many image redirects")


def normalize_image(raw: bytes, size: int, quality: int) -> bytes:
    try:
        with Image.open(io.BytesIO(raw)) as source:
            source.load()
            image = ImageOps.exif_transpose(source)
            if image.mode not in {"RGB", "RGBA"}:
                image = image.convert("RGBA")
            if image.mode == "RGBA":
                background = Image.new("RGB", image.size, "white")
                background.paste(image, mask=image.getchannel("A"))
                image = background
            else:
                image = image.convert("RGB")
            image.thumbnail((size, size), Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", (size, size), "white")
            left = (size - image.width) // 2
            top = (size - image.height) // 2
            canvas.paste(image, (left, top))
            output = io.BytesIO()
            canvas.save(output, format="JPEG", quality=quality, optimize=True, progressive=True)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageDownloadError("Downloaded file is not a usable image") from exc
