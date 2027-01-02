"""The Discord post: how many titles are new, and which ones gained a FEL scan or report."""

import re

MOST = 20
# Discord reads these as formatting; behind a backslash it shows them as they are.
FORMATTING = re.compile(r"([\\*_~`|\[\]<>])")


def _shown(title: str) -> str:
    return FORMATTING.sub(r"\\\1", title)


def _count(added: int) -> str:
    return f"{added} titles are new on the list." if added > 1 else "1 title is new on the list."


def _names(gained: list[dict]) -> str:
    plural = "s" if len(gained) > 1 else ""
    lines = [f"A disc scan or report now shows FEL for {len(gained)} title{plural}:"]
    lines += [f"- {_shown(entry['title'])} ({entry['year']})" for entry in gained[:MOST]]
    if len(gained) > MOST:
        lines.append(f"and {len(gained) - MOST} more")
    return "\n".join(lines)


def post(added: int, gained: list[dict]) -> str:
    """Return the post's text; empty when no title is new and none gained a FEL scan or report."""
    parts = [_count(added)] if added else []
    if gained:
        parts.append(_names(gained))
    return "\n\n".join(parts)
