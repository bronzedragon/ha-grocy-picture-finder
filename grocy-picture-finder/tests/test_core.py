from __future__ import annotations

import io
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from images import normalize_image
from providers import _name_score


def test_name_score_prefers_close_match():
    close = _name_score("Kraft Macaroni and Cheese", "Macaroni & Cheese", "Kraft")
    far = _name_score("Kraft Macaroni and Cheese", "Organic Tomato Soup", "Example")
    assert close > far
    assert close > 0.5


def test_normalize_image_outputs_square_jpeg():
    source = Image.new("RGBA", (300, 100), (255, 0, 0, 128))
    raw = io.BytesIO()
    source.save(raw, "PNG")
    result = normalize_image(raw.getvalue(), 512, 85)
    with Image.open(io.BytesIO(result)) as output:
        assert output.format == "JPEG"
        assert output.size == (512, 512)
        assert output.mode == "RGB"
