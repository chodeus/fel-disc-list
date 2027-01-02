"""Mark the titles that came onto the list a short time ago."""

from datetime import date

from .merge import REDDIT

NEW_DAYS = 14


def _lines(entry: dict) -> set[str]:
    return {edition["name"] for edition in entry["editions"] if edition["source"] == REDDIT}


def _keys(entry: dict) -> set:
    # The Reddit line too: a title can get its TMDB id, or another one, in a later build.
    return _lines(entry) | ({(entry["type"], entry["tmdb_id"])} if entry["tmdb_id"] else set())


def mark(entries: list[dict], previous: list[dict], today: date) -> list[dict]:
    """Set `added` to a new title's first day, else to ""; return the titles new in this build."""
    known = {key: entry.get("added", "") for entry in previous for key in _keys(entry)}
    # When a removed post is back, its films were on the list before: none of them is new.
    had_post = any(_lines(entry) for entry in previous)
    just_added = []
    for entry in entries:
        dates = [known[key] for key in _keys(entry) if key in known]
        if not dates and previous and (had_post or not _lines(entry)):
            just_added.append(entry)
            dates = [today.isoformat()]
        first = min(dates, default="")
        is_new = first and (today - date.fromisoformat(first)).days < NEW_DAYS
        entry["added"] = first if is_new else ""
    return just_added
