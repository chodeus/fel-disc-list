"""Build the list and its page: python -m fel_list."""

import argparse
import json
import os
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from . import added, discdb, merge, news, page, radarr, reddit, reports, tmdb

MAX_DROP = 0.05
KNOWN_IDS = Path(__file__).with_name("reddit_ids.json")
# The Discord post names only these: a title that Reddit alone names must go when its line goes.
WITH_FEL = ("scanned", "reported")


class DropError(RuntimeError):
    """Far fewer titles from one source than last time."""


def _titles(entries: list[dict], *statuses: str) -> dict[tuple[str, str], dict]:
    rows = (entry for entry in entries if entry["status"] in statuses)
    return {(entry["type"], entry["tmdb_id"]): entry for entry in rows}


def _gained_fel(entries: list[dict], previous: list[dict]) -> list[dict]:
    """Return the titles that gained a FEL scan or report; none when there is no last list."""
    if not previous:
        return []
    before = _titles(previous, *WITH_FEL)
    return [entry for key, entry in _titles(entries, *WITH_FEL).items() if key not in before]


def _source_counts(entries: list[dict]) -> dict[str, int]:
    on_reddit = [e for e in entries if any(x["source"] == merge.REDDIT for x in e["editions"])]
    scanned = _titles(entries, "scanned")
    return {"with a FEL scan": len(scanned), "on the Reddit list": len(on_reddit)}


def check_drop(entries: list[dict], previous: list[dict], post_deleted: bool) -> None:
    before, after = _source_counts(previous), _source_counts(entries)
    if post_deleted:
        del after["on the Reddit list"]
    for label, now in after.items():
        if not now or now < before[label] * (1 - MAX_DROP):
            raise DropError(f"titles {label} fell from {before[label]} to {now}")


def _write(path: Path, text: str) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def _report(
    entries: list[dict], previous: list[dict], just_added: list[dict], problems: list[str]
) -> None:
    counts = Counter(entry["status"] for entry in entries)
    print(
        f"{len(entries)} titles: {counts['scanned']} with a FEL scan, {counts['reported']} with "
        f"a FEL report, {counts['reddit']} on the Reddit list, {counts['old']} on the old list "
        f"only, {counts['check']} to check"
    )
    print(f"{sum(not entry['tmdb_id'] for entry in entries)} titles have no TMDB match yet")
    if previous:
        new = [entry["title"] for entry in _gained_fel(entries, previous)]
        print(f"New FEL scans and reports since the last run: {', '.join(new) or 'none'}")
        print(f"Titles new on the list since the last run: {len(just_added)}")
    for problem in problems:
        print(f"warning: {problem}", file=sys.stderr)


def _add_tmdb(films: list[dict], args: argparse.Namespace) -> tuple:
    token, cache = args.tmdb_token, args.tmdb_cache
    saved = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    # Reddit's rules: nothing of a line may stay once it is gone from the post.
    lines = {film["line"] for film in films}
    saved = {line: entry for line, entry in saved.items() if line in lines}
    titles, saved, problems = tmdb.look_up(
        films,
        token.read_text(encoding="utf-8").strip() if token.exists() else "",
        saved,
    )
    cache.parent.mkdir(parents=True, exist_ok=True)
    _write(cache, json.dumps(saved, ensure_ascii=False, indent=1) + "\n")
    return titles, problems


def _read_films(args: argparse.Namespace) -> tuple[list[dict], list[str]]:
    if args.event:
        return reddit.parse_event(json.loads(args.event.read_text(encoding="utf-8")))
    return reddit.parse(args.reddit.read_text(encoding="utf-8"))


def _read_reports(args: argparse.Namespace) -> tuple[list[dict], list[str]]:
    if not args.reports:
        return [], []
    return reports.approved(json.loads(args.reports.read_text(encoding="utf-8")))


def _build(args: argparse.Namespace, films: list[dict]) -> tuple[list[dict], list[str]]:
    old_rows = [] if args.without_old else json.loads(args.old.read_text(encoding="utf-8"))
    known = json.loads(KNOWN_IDS.read_text(encoding="utf-8"))
    titles, problems = discdb.parse(discdb.download(args.cache, args.source))
    candidates = merge.candidates(titles, old_rows)
    problems += reddit.add_tmdb_ids(films, candidates, known)
    sent, report_problems = _read_reports(args)
    known_ids = {film["tmdb_id"] for film in candidates}
    unknown = [film for film in films if film["tmdb_id"] not in known_ids]
    found, lookup_problems = _add_tmdb(merge.without_title(sent, titles) + unknown, args)
    titles += found
    report_problems += merge.add_reports(titles, sent)
    entries = merge.combine(titles, films, old_rows)
    return entries, problems + lookup_problems + report_problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="fel_list", description=__doc__)
    parser.add_argument("--old", type=Path, default=Path("local/old-list.json"))
    parser.add_argument("--without-old", action="store_true", help="leave the old list out")
    parser.add_argument("--reddit", type=Path, default=Path("local/reddit-post.txt"))
    parser.add_argument("--event", type=Path, help="GitHub event file with the Reddit app's films")
    parser.add_argument("--reports", type=Path, help="GitHub's answer with the approved reports")
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--cache", type=Path, default=Path(".cache/discdb"))
    parser.add_argument("--source", default=discdb.REPO_URL, help="git address of the disc data")
    parser.add_argument("--tmdb-token", type=Path, default=Path("local/tmdb-token.txt"))
    parser.add_argument("--tmdb-cache", type=Path, default=Path(".cache/tmdb.json"))
    parser.add_argument("--accept-drop", action="store_true", help="save even if titles vanished")
    parser.add_argument("--news", type=Path, help="file for the Discord post about new titles")
    args = parser.parse_args(argv)

    list_file = args.out / "list.json"
    try:
        previous = json.loads(list_file.read_text(encoding="utf-8")) if list_file.exists() else []
        films, post_problems = _read_films(args)
        entries, problems = _build(args, films)
        if not args.accept_drop:
            check_drop(entries, previous, post_deleted=not films)
        today = date.today()
        just_added = added.mark(entries, previous, today)
        # Before the list: a failure here must leave the last good files unchanged.
        if args.news:
            _write(args.news, news.post(len(just_added), _gained_fel(entries, previous)))
        args.out.mkdir(parents=True, exist_ok=True)
        _write(args.out / "index.html", page.render(entries, today))
        _write(args.out / "radarr.json", json.dumps(radarr.films(entries)) + "\n")
        _write(list_file, json.dumps(entries, ensure_ascii=False, indent=1) + "\n")
    except (OSError, ValueError, discdb.SourceError, reddit.PostError, DropError) as error:
        print(f"Stopped, the last good files are unchanged: {error}", file=sys.stderr)
        return 1
    _report(entries, previous, just_added, post_problems + problems)
    return 0


if __name__ == "__main__":
    sys.exit(main())
