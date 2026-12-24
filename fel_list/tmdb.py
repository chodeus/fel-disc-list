"""Look up the films that no other source describes on TMDB."""

import json
from datetime import date, timedelta
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .discdb import film_names, film_years
from .reddit import index, match

API = "https://api.themoviedb.org/3"
# TMDB's terms forbid keeping its data for longer than six months.
KEEP = timedelta(days=150)
MAX_DETAILS = 5


def _get(token: str, path: str, **query: object) -> dict:
    address = f"{API}/{path}?{urlencode(query)}"
    request = Request(address, headers={"Authorization": f"Bearer {token}"})  # noqa: S310
    with urlopen(request, timeout=30) as response:  # noqa: S310
        return json.load(response)


def _title(movie: dict) -> dict:
    return {
        "type": "movie",
        "tmdb_id": str(movie["id"]),
        "imdb_id": movie.get("imdb_id") or "",
        "title": movie.get("title") or "",
        "year": (movie.get("release_date") or "")[:4],
        "poster": movie.get("poster_path") or "",
        "names": film_names({}, movie),
        "years": film_years({}, movie),
        "editions": [],
    }


def _well_known(ids: set[str], movies: dict[str, dict]) -> dict | None:
    """Return the only film, or the one with ten times the votes of every other."""
    ranked = sorted((movies[tmdb_id] for tmdb_id in ids), key=_votes, reverse=True)
    if not ranked or (len(ranked) > 1 and _votes(ranked[0]) < 10 * max(_votes(ranked[1]), 1)):
        return None
    return _title(ranked[0])


def _votes(movie: dict) -> int:
    return movie.get("vote_count") or 0


def _search(token: str, film: dict) -> dict | None:
    movies = {}
    for name in film["names"]:
        for year in ({"year": film["year"]}, {}):
            results = _get(token, "search/movie", query=name, **year)["results"]
            movies |= {str(movie["id"]): movie for movie in results}
            if ids := match(film, index([_title(movie) for movie in movies.values()])):
                return _well_known(ids, movies)

    # TMDB also searches translated titles, which only the details show.
    near = [
        m for m in movies.values() if any(abs(y - film["year"]) <= 1 for y in film_years({}, m))
    ]
    details = {}
    for movie in near[:MAX_DETAILS]:
        path = f"movie/{movie['id']}"
        details[str(movie["id"])] = _get(token, path, append_to_response="alternative_titles")
    return _well_known(match(film, index([_title(m) for m in details.values()])), details)


def _fetch(token: str, film: dict) -> dict | None:
    if not film["tmdb_id"]:
        return _search(token, film)
    try:
        return _title(_get(token, f"movie/{film['tmdb_id']}"))
    except HTTPError as error:
        if error.code == 404:
            return None
        raise


def look_up(films: list[dict], token: str, saved: dict) -> tuple[list[dict], dict, list[str]]:
    """Set tmdb_id on the films; return their titles, what to save, and the problems."""
    oldest = (date.today() - KEEP).isoformat()
    saved = {line: entry for line, entry in saved.items() if entry["date"] > oldest}
    titles, problems, waiting = [], [], []
    for film in films:
        entry = saved.get(film["line"])
        if not entry or film["tmdb_id"] not in ("", entry["title"]["tmdb_id"]):
            waiting.append(film)
    if waiting and not token:
        problems.append(f"no TMDB token; films without a poster or link: {len(waiting)}")
        waiting = []
    for count, film in enumerate(waiting):
        try:
            title = _fetch(token, film)
        except (OSError, ValueError, KeyError) as error:
            left = len(waiting) - count
            problems.append(
                f"TMDB stopped answering ({error}); films left for the next run: {left}"
            )
            break
        if title:
            saved[film["line"]] = {"date": date.today().isoformat(), "title": title}
        else:
            problems.append(f"TMDB: no clear match for {film['line']}")
    for film in films:
        if entry := saved.get(film["line"]):
            film["tmdb_id"] = entry["title"]["tmdb_id"]
            titles.append(entry["title"])
    return titles, saved, problems
