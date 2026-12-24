"""Combine disc scans, the Reddit post and the old list into one entry per title."""

import re
from collections import defaultdict

from .reddit import THREAD_URL

TMDB_POSTER = "https://image.tmdb.org/t/p/w342"
LOCAL_POSTERS = "../local/posters/"
REDDIT = "Reddit list"


def _known(value: object) -> str:
    return "" if value in (None, "", "Unknown") else str(value)


def _known_list(value: object) -> list[str]:
    return [item for item in value if _known(item)] if isinstance(value, list) else []


def _old_edition(row: dict) -> dict:
    label = _known(row.get("source_label"))
    return {
        "name": row["movie_title"],
        "date": _known(row.get("bluray_release_date")),
        "layer": "",
        "audio": _known_list(row.get("audio_formats")),
        "source": f"Old list ({label})" if label else "Old list",
        "url": _known(row.get("source_url")),
    }


def _reddit_edition(film: dict) -> dict:
    return {
        "name": film["line"],
        "date": "",
        "layer": "",
        "audio": [],
        "source": REDDIT,
        "url": THREAD_URL,
    }


def _films_by_id(titles: list[dict]) -> dict[str, dict]:
    return {title["tmdb_id"]: title for title in titles if title["type"] == "movie"}


def without_title(reports: list[dict], titles: list[dict]) -> list[dict]:
    """Return the reported films that no title describes, ready to look up on TMDB."""
    ids = {report["tmdb_id"] for report in reports} - set(_films_by_id(titles))
    return [{"line": f"TMDB film {tmdb_id}", "tmdb_id": tmdb_id} for tmdb_id in sorted(ids)]


def add_reports(titles: list[dict], reports: list[dict]) -> list[str]:
    """Add each report to its film as an edition; return the reports with no film."""
    by_id, problems = _films_by_id(titles), []
    for report in reports:
        if film := by_id.get(report["tmdb_id"]):
            edition = {"name": report["disc"], "date": "", "layer": report["layer"], "audio": []}
            edition |= {"source": report["name"], "url": report["url"], "reported": True}
            film["editions"] = [*film["editions"], edition]
        else:
            film_id = report["tmdb_id"]
            problems.append(f"{report['name']} is left out: no details of TMDB film {film_id}")
    return problems


def _status(editions: list[dict], films: list[dict]) -> str:
    layers = {(edition["layer"], edition.get("reported", False)) for edition in editions}
    if ("FEL", False) in layers:
        return "scanned"
    if ("FEL", True) in layers:
        return "reported"
    if layers:
        return "check"
    return "reddit" if films else "old"


def _poster(scan: dict, rows: list[dict]) -> str:
    if scan.get("poster"):
        return TMDB_POSTER + scan["poster"]
    paths = (_known(row.get("poster_path")) for row in rows)
    return next((LOCAL_POSTERS + p.rpartition("/")[2] for p in paths if p), "")


def _sort_key(entry: dict) -> tuple[str, str]:
    return re.sub(r"^(the|a|an) ", "", entry["title"].casefold()), entry["year"]


def _merge_same_title(titles: list[dict]) -> dict[tuple[str, str], dict]:
    by_id = {}
    for title in titles:
        key = title["type"], title["tmdb_id"]
        if key in by_id:
            by_id[key]["editions"] = by_id[key]["editions"] + title["editions"]
        else:
            by_id[key] = dict(title)
    return by_id


def candidates(titles: list[dict], old_rows: list[dict]) -> list[dict]:
    """Return the films, with names and years, that a Reddit line can be matched to."""
    films = [title for title in titles if title["type"] == "movie"]
    for row in old_rows:
        if row["media_type"] == "movie":
            year = _known(row.get("release_date"))[:4]
            years = [int(year)] if year.isdigit() else []
            film = {"tmdb_id": str(row["tmdb_id"]), "names": [row["movie_title"]], "years": years}
            films.append(film)
    return films


def _entry(key: tuple[str, str], scan: dict, films: list[dict], rows: list[dict]) -> dict:
    names = [row["movie_title"] for row in rows]
    # The second name in a Reddit line is the English one.
    names += [film["names"][:2][-1] for film in films if not rows]
    years = [_known(row.get("release_date"))[:4] for row in rows]
    years += [str(film["year"]) for film in films if not rows]
    editions = scan.get("editions", [])
    return {
        "title": scan.get("title") or min(names, key=len),
        "year": scan.get("year") or min(years),
        "type": key[0],
        "tmdb_id": key[1] if key[1].isdigit() else "",
        "imdb_id": scan.get("imdb_id") or _known(rows[0].get("imdb_id") if rows else ""),
        "poster": _poster(scan, rows),
        "status": _status(editions, films),
        "editions": editions
        + [_reddit_edition(f) for f in films]
        + [_old_edition(r) for r in rows],
    }


def combine(titles: list[dict], films: list[dict], old_rows: list[dict]) -> list[dict]:
    """Keep titles with a FEL scan or report, and all that Reddit or the old list names."""
    scans, reddit, old = _merge_same_title(titles), defaultdict(list), defaultdict(list)
    for film in films:
        reddit["movie", film["tmdb_id"] or film["line"]].append(film)
    for row in old_rows:
        old[row["media_type"], str(row["tmdb_id"])].append(row)

    with_fel = {k for k, t in scans.items() if any(e["layer"] == "FEL" for e in t["editions"])}
    entries = [
        _entry(key, scans.get(key, {}), reddit.get(key, []), old.get(key, []))
        for key in with_fel | set(reddit) | set(old)
    ]
    return sorted(entries, key=_sort_key)
