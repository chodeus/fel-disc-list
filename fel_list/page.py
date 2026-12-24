"""Render the list as one HTML page."""

import json
from datetime import date
from pathlib import Path

TEMPLATE = Path(__file__).with_name("page.html")


def render(entries: list[dict], built: date) -> str:
    # "<" is escaped so that no title can close the script element.
    data = json.dumps(entries, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = TEMPLATE.read_text(encoding="utf-8")
    return template.replace("{{BUILT}}", built.isoformat()).replace("{{DATA}}", data)
