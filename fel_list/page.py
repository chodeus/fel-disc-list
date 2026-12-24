"""Render the list as one HTML page."""

import json
from base64 import b64encode
from datetime import date
from pathlib import Path

TEMPLATE = Path(__file__).with_name("page.html")
# TMDB's terms require its logo, unchanged, on a page that uses its data.
LOGO = Path(__file__).with_name("tmdb-logo.svg")


def render(entries: list[dict], built: date) -> str:
    # "<" is escaped so that no title can close the script element.
    data = json.dumps(entries, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = TEMPLATE.read_text(encoding="utf-8")
    logo = b64encode(LOGO.read_bytes()).decode()
    page = template.replace("{{BUILT}}", built.isoformat()).replace("{{TMDB_LOGO}}", logo)
    return page.replace("{{DATA}}", data)
