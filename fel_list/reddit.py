"""Read the film list from the top post of the r/CoreElecOS thread."""

import re
import unicodedata
from collections import defaultdict

THREAD_URL = (
    "https://www.reddit.com/r/CoreElecOS/comments/1j3lgw2/list_of_dolby_vision_p7fel_films/"
)
START = "List of P7-FEL films:"
FILM = re.compile(r"(.+?)\s*\[(\d{4})\]")


class PostError(RuntimeError):
    """The post does not hold a film list."""


def parse(post: str) -> tuple[list[dict], list[str]]:
    """Return the films in the post, and every line that could not be read."""
    return _read(post.partition(START)[2], f"the Reddit post has no films after {START!r}")


def parse_event(event: dict) -> tuple[list[dict], list[str]]:
    """Return the films that the Reddit app sent, or none when the post was deleted."""
    inputs = event.get("inputs") or {}
    if inputs.get("deleted") == "true":
        return [], ["the Reddit post was deleted, so its films were removed"]
    films, problems = _read(inputs.get("films") or "", "the Reddit app sent no films")
    if inputs.get("unread", "0") != "0":
        problems.append(f"Reddit post: the app could not read {inputs['unread']} lines")
    return films, problems


def _read(text: str, empty: str) -> tuple[list[dict], list[str]]:
    films, problems = [], []
    for line in filter(None, map(str.strip, text.splitlines())):
        if match := FILM.fullmatch(line):
            films.append({"line": line, "names": match[1].split(" AKA "), "year": int(match[2])})
        else:
            problems.append(f"Reddit post: cannot read the line {line!r}")
    if not films:
        raise PostError(empty)
    return films, problems


def _name_key(name: str) -> str:
    folded = unicodedata.normalize("NFKD", name.casefold().replace("&", " and "))
    words = re.sub(r"[^\w\s]", "", folded).split()
    return "".join(words[1:] if words[:1] in (["the"], ["a"], ["an"]) else words)


def index(candidates: list[dict]) -> dict[str, dict[str, set[int]]]:
    """Map each plain film name to the years of every TMDB id that has it."""
    names = defaultdict(lambda: defaultdict(set))
    for film in candidates:
        for name in film["names"]:
            names[_name_key(name)][film["tmdb_id"]] |= set(film["years"])
    return names


def match(film: dict, names: dict[str, dict[str, set[int]]]) -> set[str]:
    """Return the TMDB ids that share a name with the film and are closest to its year."""
    distance = {}
    for name in film["names"]:
        for tmdb_id, years in names.get(_name_key(name), {}).items():
            gap = min((abs(year - film["year"]) for year in years), default=99)
            distance[tmdb_id] = min(gap, distance.get(tmdb_id, 99))
    closest = min(distance.values(), default=99)
    # Release years differ by one between countries; more than that is another film.
    return {tmdb_id for tmdb_id, gap in distance.items() if gap == closest <= 1}


def add_tmdb_ids(films: list[dict], candidates: list[dict], known: dict[str, str]) -> list[str]:
    """Set tmdb_id on each film: from `known` by its line, else by name and year."""
    names, problems = index(candidates), []
    for film in films:
        found = {known[film["line"]]} if film["line"] in known else match(film, names)
        film["tmdb_id"] = found.pop() if len(found) == 1 else ""
        if found:
            problems.append(f"Reddit post: {film['line']} fits more than one film")
    return problems
