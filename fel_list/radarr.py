"""Build the file that Radarr's "Custom Lists" import list reads."""

CONFIRMED = {"scanned", "reported", "reddit"}


def films(entries: list[dict]) -> list[dict]:
    """Return the TMDB id of each film that a scan, a report or the Reddit post confirms."""
    return [
        {"id": int(entry["tmdb_id"])}
        for entry in entries
        if entry["type"] == "movie" and entry["status"] in CONFIRMED and entry["tmdb_id"]
    ]
