from __future__ import annotations

import logging
import os
import threading
import time
from datetime import timezone

from flask import Flask, flash, redirect, render_template, request, send_file, url_for

from config import Settings
from ingress import IngressPrefixMiddleware
from grocy import GrocyClient
from images import ImageDownloadError, download_image, normalize_image
from providers import ProductImageFinder
from scanner import PictureScanner
from store import PersistentStore

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
LOGGER = logging.getLogger(__name__)

settings = Settings.from_environment()
store = PersistentStore(settings.data_dir / "state.json")
grocy = GrocyClient(settings.grocy_url, settings.grocy_api_key)
finder = ProductImageFinder(
    grocy=grocy,
    contact=settings.off_contact,
    max_candidates=settings.max_candidates,
    minimum_name_score=settings.minimum_name_score,
    allow_name_search=settings.allow_name_search,
)
scanner = PictureScanner(
    grocy=grocy,
    finder=finder,
    store=store,
    image_size=settings.image_size,
    jpeg_quality=settings.jpeg_quality,
    allow_private_image_urls=settings.allow_private_image_urls,
    auto_upload_barcode_matches=settings.auto_upload_barcode_matches,
)


app = Flask(__name__)
app.secret_key = store.secret_key
app.wsgi_app = IngressPrefixMiddleware(app.wsgi_app)
app.config.update(MAX_CONTENT_LENGTH=1 * 1024 * 1024)


def _format_scan_time():
    if scanner.last_scan is None:
        return "Never"
    return scanner.last_scan.astimezone().strftime("%Y-%m-%d %I:%M:%S %p %Z")


@app.get("/health")
def health():
    return {"status": "ok", "scanning": scanner.scanning}, 200


@app.get("/")
def index():
    include_ignored = request.args.get("show") == "ignored"
    items = scanner.snapshot(include_ignored=include_ignored)
    ignored = store.ignored()
    return render_template(
        "index.html",
        items=items,
        ignored=ignored,
        ignored_count=len(ignored),
        show_ignored=include_ignored,
        scanner=scanner,
        grocy_url=settings.grocy_url,
        last_scan=_format_scan_time(),
    )


@app.post("/scan")
def scan_now():
    if scanner.scan_async():
        flash("Scan started. Refresh this page in a moment.", "success")
    else:
        flash("A scan is already running.", "warning")
    return redirect(url_for("index"))


@app.post("/upload/<int:product_id>/<int:candidate_index>")
def upload(product_id: int, candidate_index: int):
    try:
        filename = scanner.upload(product_id, candidate_index)
        flash(f"Picture uploaded as {filename}.", "success")
    except Exception as exc:
        LOGGER.exception("Picture upload failed")
        flash(f"Upload failed: {exc}", "error")
    return redirect(url_for("index"))


@app.post("/upload-exact")
def upload_exact():
    uploaded = 0
    failed = 0
    for item in scanner.snapshot():
        if not item.best_candidate or not item.best_candidate.exact_barcode:
            continue
        try:
            scanner.upload(item.product_id, 0)
            uploaded += 1
        except Exception:
            failed += 1
            LOGGER.exception("Exact-barcode bulk upload failed for product %s", item.product_id)
    if uploaded:
        flash(f"Uploaded {uploaded} exact barcode match(es).", "success")
    if failed:
        flash(f"{failed} exact barcode upload(s) failed; see the app log.", "error")
    if not uploaded and not failed:
        flash("No exact barcode matches are ready to upload.", "warning")
    return redirect(url_for("index"))


@app.post("/manual/<int:product_id>")
def manual_upload(product_id: int):
    image_url = request.form.get("image_url", "").strip()
    if not image_url:
        flash("Enter an image URL.", "warning")
        return redirect(url_for("index"))
    try:
        filename = scanner.upload_manual(product_id, image_url)
        flash(f"Manual picture uploaded as {filename}.", "success")
    except Exception as exc:
        LOGGER.exception("Manual picture upload failed")
        flash(f"Manual upload failed: {exc}", "error")
    return redirect(url_for("index"))


@app.post("/ignore/<int:product_id>")
def ignore(product_id: int):
    scanner.ignore(product_id)
    flash("Product hidden from the review queue.", "success")
    return redirect(url_for("index"))


@app.post("/restore/<int:product_id>")
def restore(product_id: int):
    scanner.restore(product_id)
    flash("Product returned to the review queue.", "success")
    return redirect(url_for("index", show="ignored"))


@app.post("/restore-all")
def restore_all():
    store.restore_all()
    flash("All hidden products restored.", "success")
    return redirect(url_for("index"))


@app.get("/candidate/<int:product_id>/<int:candidate_index>")
def candidate_image(product_id: int, candidate_index: int):
    item = next((entry for entry in scanner.snapshot(include_ignored=True) if entry.product_id == product_id), None)
    if item is None or candidate_index < 0 or candidate_index >= len(item.candidates):
        return "Candidate not found", 404
    candidate = item.candidates[candidate_index]
    try:
        raw = download_image(candidate.image_url, settings.allow_private_image_urls)
        preview = normalize_image(raw, min(settings.image_size, 600), 82)
    except ImageDownloadError as exc:
        return str(exc), 502
    return send_file(__import__("io").BytesIO(preview), mimetype="image/jpeg", max_age=3600)


def scheduled_scan_loop() -> None:
    interval = settings.scan_interval_hours * 3600
    if interval <= 0:
        return
    while True:
        time.sleep(interval)
        scanner.scan()


if settings.scan_on_start:
    scanner.scan_async()
if settings.scan_interval_hours > 0:
    threading.Thread(target=scheduled_scan_loop, name="scheduled-scan", daemon=True).start()
