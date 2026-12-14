from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    grocy_url: str
    grocy_api_key: str
    scan_on_start: bool
    scan_interval_hours: int
    allow_name_search: bool
    auto_upload_barcode_matches: bool
    max_candidates: int
    minimum_name_score: float
    image_size: int
    jpeg_quality: int
    allow_private_image_urls: bool
    off_contact: str
    data_dir: Path

    @classmethod
    def from_environment(cls) -> "Settings":
        data_dir = Path(os.getenv("GPF_DATA_DIR", "/data"))
        data_dir.mkdir(parents=True, exist_ok=True)
        return cls(
            grocy_url=os.getenv("GPF_GROCY_URL", "http://grocy.example.invalid:9192").rstrip("/"),
            grocy_api_key=os.getenv("GPF_GROCY_API_KEY", ""),
            scan_on_start=_bool("GPF_SCAN_ON_START", True),
            scan_interval_hours=max(0, _int("GPF_SCAN_INTERVAL_HOURS", 24)),
            allow_name_search=_bool("GPF_ALLOW_NAME_SEARCH", True),
            auto_upload_barcode_matches=_bool("GPF_AUTO_UPLOAD_BARCODE_MATCHES", False),
            max_candidates=min(10, max(1, _int("GPF_MAX_CANDIDATES", 5))),
            minimum_name_score=min(1.0, max(0.0, _float("GPF_MINIMUM_NAME_SCORE", 0.45))),
            image_size=min(1600, max(256, _int("GPF_IMAGE_SIZE", 800))),
            jpeg_quality=min(95, max(60, _int("GPF_JPEG_QUALITY", 88))),
            allow_private_image_urls=_bool("GPF_ALLOW_PRIVATE_IMAGE_URLS", False),
            off_contact=os.getenv("GPF_OFF_CONTACT", "home-assistant.local").strip(),
            data_dir=data_dir,
        )
