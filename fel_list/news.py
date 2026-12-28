"""The Discord post that names the titles new since the last build."""

import re

MOST = 20
# Discord reads these as formatting; behind a backslash it shows them as they are.
FORMATTING = re.compile(r"([\\*_~`|\[\]<>])")


def _key(entry: dict) -> tuple[str, str]:
    return entry["type"], entry["tmdb_id"] or entry["title"]


def _shown(title: str) -> str:
    return FORMATTING.sub(r"\\\1", title)


def post(entries: list[dict], previous: list[dict]) -> str:
    """Return the post's text: empty with no earlier list to compare with, or no new title."""
    before = {_key(entry) for entry in previous}
    new = [entry for entry in entries if _key(entry) not in before] if previous else []
    if not new:
        return ""
    lines = [f"{len(new)} new title{'s' if len(new) > 1 else ''}:"]
    lines += [f"- {_shown(entry['title'])} ({entry['year']})" for entry in new[:MOST]]
    if len(new) > MOST:
        lines.append(f"and {len(new) - MOST} more")
    return "\n".join(lines)
