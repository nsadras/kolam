import json
import logging
import os
import threading
import time
from pathlib import Path

from flask import Flask, Response, send_file
from waitress import serve

from artwork import STYLES, render
from wardrobe import select_outfit

logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder=None)
data = Path(os.environ.get("DATA_DIR", "data")).resolve()
display = Path(__file__).parent / "display"


def current() -> dict:
    try:
        return json.loads((data / "current.json").read_text())
    except FileNotFoundError:
        return {}


def refresh(previous: dict) -> None:
    outfit_id, garments = select_outfit()
    style = (previous.get("style", -1) + 1) % len(STYLES)
    filename, medium, palette = render(data, garments, style)
    record = {
        "file": filename,
        "medium": medium,
        "palette": palette,
        "style": style,
        "outfit_id": outfit_id,
        "item_ids": [g.id for g in garments],
        "updated": time.time(),
    }
    # Publish the complete image and its source references before switching the display.
    encoded = json.dumps(record, indent=2)
    (data / filename).with_suffix(".json").write_text(encoded)
    temp = data / "current.tmp"
    temp.write_text(encoded)
    temp.replace(data / "current.json")
    logger.info("Published %s for outfit %s", medium, outfit_id)


def schedule(interval: int) -> None:
    while True:
        try:
            previous = current()
            time.sleep(max(0, previous.get("updated", 0) + interval - time.time()))
            refresh(previous)
        except Exception:
            logger.exception("Refresh failed, retaining the last composition")
            time.sleep(min(interval, 60))


@app.get("/")
def index():
    return send_file(display / "index.html", max_age=0)


@app.get("/sw.js")
def service_worker():
    return send_file(display / "sw.js", max_age=0)


@app.get("/art.jpg")
def artwork():
    record = current()
    if not record:
        return Response(status=503, headers={"Retry-After": "5"})
    return send_file(data / record["file"], etag=record["file"], max_age=0)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    interval = int(os.environ.get("REFRESH_SECONDS", "86400"))
    if interval <= 0:
        raise SystemExit("REFRESH_SECONDS must be positive")
    data.mkdir(parents=True, exist_ok=True)
    threading.Thread(target=schedule, args=(interval,), daemon=True).start()
    serve(app, host=os.environ.get("BIND", "127.0.0.1"), port=8787)
