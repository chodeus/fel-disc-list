"""The Discord post that names the titles with a new FEL disc scan or report."""

import re

MOST = 20
# Discord reads these as formatting; behind a backslash it shows them as they are.
FORMATTING = re.compile(r"([\\*_~`|\[\]<>])")


def _shown(title: str) -> str:
    return FORMATTING.sub(r"\\\1", title)


def post(gained: list[dict]) -> str:
    """Return the post's text for the titles that gained a FEL scan or report; empty for none."""
    if not gained:
        return ""
    plural = "s" if len(gained) > 1 else ""
    lines = [f"A disc scan or report now shows FEL for {len(gained)} title{plural}:"]
    lines += [f"- {_shown(entry['title'])} ({entry['year']})" for entry in gained[:MOST]]
    if len(gained) > MOST:
        lines.append(f"and {len(gained) - MOST} more")
    return "\n".join(lines)
