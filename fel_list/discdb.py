"""Read Dolby Vision layers from TheDiscDb's public data repository."""

import json
import os
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

REPO_URL = "https://github.com/TheDiscDb/data"
REF = "refs/heads/latest"
WANTED = re.compile(
    r"data/(movie|series)/[^/]+/"
    r"(?:(?:metadata|tmdb)\.json|[^/]+/(?:release\.json|disc\d+\.(?:json|ref)))"
)
LAYER = re.compile(r"BL\+(FEL|MEL)\+RPU")
MAIN_ITEMS = {"MainMovie", "Episode"}


class SourceError(RuntimeError):
    """TheDiscDb could not be read in full."""


def _git(cache: Path, *args: str, stdin: str | None = None) -> bytes:
    # Without GIT_NO_LAZY_FETCH, git downloads missing files one at a time.
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
    result = subprocess.run(  # noqa: S603
        ["git", "-C", str(cache), *args],  # noqa: S607
        input=stdin.encode() if stdin is not None else None,
        capture_output=True,
        env=env,
    )
    if result.returncode:
        detail = result.stderr.decode(errors="replace").strip()
        raise SourceError(f"git {' '.join(args[:4])} failed: {detail}")
    return result.stdout


def _missing(cache: Path, oids: list[str]) -> list[str]:
    lines = _git(cache, "cat-file", "--batch-check", stdin="\n".join(oids) + "\n")
    return [line.split()[0] for line in lines.decode().splitlines() if line.endswith(" missing")]


def _read_blobs(cache: Path, oids: list[str]) -> dict[str, bytes]:
    out = _git(cache, "cat-file", "--batch", stdin="\n".join(oids) + "\n")
    blobs, at = {}, 0
    while at < len(out):
        header_end = out.index(b"\n", at)
        oid, _kind, size = out[at:header_end].decode().split()
        start = header_end + 1
        blobs[oid] = out[start : start + int(size)]
        at = start + int(size) + 1
    return blobs


def download(cache: Path, url: str = REPO_URL) -> dict[str, bytes]:
    """Return the wanted files of the newest commit, fetching only what is not cached."""
    cache.mkdir(parents=True, exist_ok=True)
    _git(cache, "init", "--bare", "--quiet", "--template=")
    _git(cache, "config", "remote.origin.url", url)
    _git(cache, "config", "remote.origin.promisor", "true")
    fetch = ("fetch", "--quiet", "--no-tags", "--filter=blob:none", "origin")
    _git(cache, *fetch, "--depth=1", f"+HEAD:{REF}")

    paths = {}
    for entry in _git(cache, "ls-tree", "-r", "-z", REF).decode().split("\0"):
        info, _, path = entry.partition("\t")
        if WANTED.fullmatch(path):
            paths[path] = info.split()[2]
    oids = sorted(set(paths.values()))
    if not oids:
        raise SourceError("TheDiscDb has no disc files where this program expects them")
    if missing := _missing(cache, oids):
        # noop: otherwise the server assumes we hold every file of a commit we already have.
        blob_fetch = ("-c", "fetch.negotiationAlgorithm=noop", *fetch, "--no-write-fetch-head")
        _git(cache, *blob_fetch, "--stdin", stdin="\n".join(missing) + "\n")
        if still := _missing(cache, oids):
            raise SourceError(f"{len(still)} files did not download")
    blobs = _read_blobs(cache, oids)
    return {path: blobs[oid] for path, oid in paths.items()}


def _load_json(files: dict[str, bytes]) -> tuple[dict[str, dict], list[str]]:
    docs, problems = {}, []
    for path, raw in files.items():
        try:
            doc = json.loads(raw.decode("utf-8-sig"))
        except ValueError:
            doc = None
        if isinstance(doc, dict):
            docs[path] = doc
        else:
            problems.append(f"{path}: not readable as JSON")
    return docs, problems


def _audio_label(track: dict) -> str:
    channels = (track.get("AudioType") or "").removeprefix("Surround ")
    language = f"({track['Language']})" if track.get("Language") else ""
    return " ".join(part for part in (track.get("Name"), channels, language) if part)


def _main_layers(discs: list[dict]) -> tuple[set[str], list[str]]:
    layers, audio = set(), {}
    for disc in discs:
        for title in disc.get("Titles") or []:
            if (title.get("Item") or {}).get("Type") not in MAIN_ITEMS:
                continue
            tracks = title.get("Tracks") or []
            found = {m[1] for t in tracks if (m := LAYER.search(t.get("Name") or ""))}
            if found:
                layers |= found
                audio |= {_audio_label(t): None for t in tracks if t.get("Type") == "Audio"}
    return layers, list(audio)


def _discs_by_release(docs: dict[str, dict]) -> tuple[dict[str, list[dict]], list[str]]:
    releases, problems = defaultdict(list), []
    for path, doc in docs.items():
        folder, _, name = path.rpartition("/")
        if not name.startswith("disc"):
            continue
        if name.endswith(".ref"):
            # A .ref points at the same disc in another release of the title.
            target = f"data/{doc.get('releasePath')}/{doc.get('disc')}.json"
            doc = docs.get(target)
            if doc is None:
                problems.append(f"{path}: points at a missing disc")
                continue
        releases[folder].append(doc)
    return releases, problems


def film_names(meta: dict, tmdb: dict) -> list[str]:
    others = (tmdb.get("alternative_titles") or {}).get("titles") or []
    names = [meta.get("Title"), tmdb.get("title"), tmdb.get("original_title")]
    return [name for name in names + [other.get("title") for other in others] if name]


def film_years(meta: dict, tmdb: dict) -> list[int]:
    years = (str(meta.get("Year") or ""), (tmdb.get("release_date") or "")[:4])
    return [int(year) for year in years if year.isdigit()]


def parse(files: dict[str, bytes]) -> tuple[list[dict], list[str]]:
    """Return every title, with the editions whose main film has a known layer."""
    docs, problems = _load_json(files)
    releases, bad_refs = _discs_by_release(docs)
    problems += bad_refs

    editions = defaultdict(list)
    for folder, discs in sorted(releases.items()):
        layers, audio = _main_layers(discs)
        if not layers:
            continue
        release = docs.get(f"{folder}/release.json", {})
        editions[folder.rpartition("/")[0]].append(
            {
                "name": release.get("Title") or folder.rpartition("/")[2],
                "date": (release.get("ReleaseDate") or "")[:10],
                "layer": "FEL" if "FEL" in layers else "MEL",
                "audio": audio,
                "source": "TheDiscDb",
                "url": f"{REPO_URL}/tree/main/{quote(folder)}",
            }
        )

    titles = []
    folders = {path.rpartition("/")[0] for path in docs if path.endswith("/metadata.json")}
    for folder in sorted(folders | set(editions)):
        meta = docs.get(f"{folder}/metadata.json", {})
        tmdb = docs.get(f"{folder}/tmdb.json", {})
        ids = meta.get("ExternalIds") or {}
        tmdb_id = str(ids.get("Tmdb") or tmdb.get("id") or "")
        if not tmdb_id:
            if editions[folder]:
                problems.append(f"{folder}: has a layer but no TMDB id")
            continue
        titles.append(
            {
                "type": "movie" if folder.startswith("data/movie/") else "tv",
                "tmdb_id": tmdb_id,
                "imdb_id": ids.get("Imdb") or "",
                "title": meta.get("Title") or folder.rpartition("/")[2],
                "year": str(meta.get("Year") or ""),
                "poster": tmdb.get("poster_path") or "",
                "names": film_names(meta, tmdb),
                "years": film_years(meta, tmdb),
                "editions": editions[folder],
            }
        )
    return titles, problems
