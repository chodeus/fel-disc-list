import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import FEL, MEL, video
from test_tmdb import movie, tmdb  # noqa: F401

from fel_list.reports import FIELDS

FORM = Path(__file__).parents[1] / ".github/ISSUE_TEMPLATE/report-a-disc.yml"
HDRPROBE = """── DOLBY VISION ──
  Structure         Single track, dual layer
  Profile           7.6 ({})"""
HDRPROBE_FEL = HDRPROBE.format("FEL") + "\n  Reconstruction    12-bit (10-bit BL + FEL residual)"


def body(film="https://www.themoviedb.org/movie/247", disc="Kino 4K", layer="FEL", proof=None):
    """The text that GitHub makes of the form."""
    proof = proof or (HDRPROBE_FEL if layer == "FEL" else HDRPROBE.format(layer))
    return (
        f"### Film\n\n{film}\n\n### Disc\n\n{disc}\n\n### Layer\n\n{layer}\n\n"
        f"### Proof\n\n```text\n{proof}\n```"
    )


def issue(number, text, approved="2026-12-24T10:00:00Z", edited=None, state="OPEN"):
    events = [{"createdAt": "2026-12-24T09:00:00Z", "label": {"name": "disc report"}}]
    if approved:
        events.append({"createdAt": approved, "label": {"name": "approved"}})
    return {
        "number": number,
        "state": state,
        "url": f"https://github.com/chodeus/fel-disc-list/issues/{number}",
        "body": text,
        "lastEditedAt": edited,
        "labels": {"nodes": [event["label"] for event in events]},
        "timelineItems": {"nodes": events},
    }


@pytest.fixture
def with_reports(tmp_path, build):
    def run(*issues, extra=(), **sources):
        pages = [{"data": {"repository": {"issues": {"nodes": [one]}}}} for one in issues]
        file = tmp_path / "reports.json"
        file.write_text(json.dumps(pages))
        return build("--reports", str(file), *extra, **sources)

    return run


def radarr(tmp_path):
    return [film["id"] for film in json.loads((tmp_path / "out" / "radarr.json").read_text())]


def test_form_asks_for_the_fields_that_are_read():
    text = FORM.read_text()
    assert tuple(re.findall(r"^      label: (.+)$", text, re.M)) == FIELDS
    assert "options: [FEL, MEL]" in text


def test_fel_report_puts_a_film_with_only_a_mel_scan_on_the_list(tmp_path, source, with_reports):
    source.title("movie/Full (2001)", 1, video(FEL))
    source.title("movie/Killing (2001)", 247, video(MEL))

    code, entries = with_reports(issue(12, body()), reddit=["Killing [2001]"])

    assert (code, entries["Killing"]["status"]) == (0, "reported")
    editions = [(e["source"], e["name"], e["layer"]) for e in entries["Killing"]["editions"]]
    assert editions == [
        ("TheDiscDb", "2024-4k", "MEL"),
        ("Report #12", "Kino 4K", "FEL"),
        ("Reddit list", "Killing [2001]", ""),
    ]
    assert radarr(tmp_path) == [1, 247]


def test_discord_post_names_a_film_at_its_fel_report_and_not_again_at_its_scan(
    tmp_path, source, with_reports
):
    news = tmp_path / "news.txt"
    source.title("movie/Full (2001)", 1, video(FEL))
    source.title("movie/Killing (2001)", 247, video(MEL))
    with_reports(extra=["--news", str(news)])
    before_the_report = news.read_text()

    with_reports(issue(12, body()), extra=["--news", str(news)])
    at_the_report = news.read_text()
    source.title("movie/Killing (2001)", 247, video(FEL))
    _, entries = with_reports(issue(12, body()), extra=["--news", str(news)])

    assert (before_the_report, entries["Killing"]["status"]) == ("", "scanned")
    assert at_the_report == (
        "1 title is new on the list.\n\n"
        "A disc scan or report now shows FEL for 1 title:\n- Killing (2001)"
    )
    assert news.read_text() == ""


def test_scan_counts_more_than_a_report(source, with_reports):
    source.title("movie/Full (2001)", 1, video(FEL))
    link = "https://www.themoviedb.org/movie/1-full"

    _, entries = with_reports(issue(1, body(link, layer="MEL")), issue(2, body(link)))

    assert entries["Full"]["status"] == "scanned"
    assert [e["layer"] for e in entries["Full"]["editions"]] == ["FEL", "MEL", "FEL"]


def test_mel_report_marks_a_reddit_film_but_adds_no_film(tmp_path, source, with_reports):
    source.title("movie/Full (2001)", 1, video(FEL))
    source.title("movie/Listed (2001)", 2, video(""))
    source.title("movie/Nowhere (2001)", 3, video(""))
    reports = [
        issue(n, body(f"https://www.themoviedb.org/movie/{n}", layer="MEL")) for n in (2, 3)
    ]

    _, entries = with_reports(*reports, reddit=["Listed [2001]"])

    assert {title: e["status"] for title, e in entries.items()} == {
        "Full": "scanned",
        "Listed": "check",
    }
    assert radarr(tmp_path) == [1]


def test_film_that_no_source_knows_gets_its_details_from_tmdb(tmdb, with_reports, capsys):  # noqa: F811
    tmdb.movies = [movie(247, "The Killing", "1956-06-06")]

    def https_open(request, answer=tmdb.https_open):
        if request.full_url.partition("?")[0].endswith("/movie/999"):
            return tmdb.answer(request, 404, {"status_code": 34, "success": False})
        return answer(request)

    tmdb.https_open = https_open
    gone = issue(8, body("https://www.themoviedb.org/movie/999"))
    # "TMDB film 999" sorts after 247, so a third film shows that the run went on.
    tmdb.movies.append(movie(9991, "Later", "1960-01-01"))
    later = issue(9, body("https://themoviedb.org/movie/9991"))

    code, entries = with_reports(issue(7, body()), gone, later)

    assert (code, set(entries)) == (0, {"Full", "The Killing", "Later"})
    killing = entries["The Killing"]
    assert (killing["year"], killing["status"]) == ("1956", "reported")
    assert killing["poster"] == "https://image.tmdb.org/t/p/w342/247.jpg"
    warnings = capsys.readouterr().err
    assert "Report #8 is left out: no details of TMDB film 999" in warnings


def test_reported_film_stays_when_tmdb_fails_on_a_reddit_film(tmdb, with_reports):  # noqa: F811
    tmdb.movies = [movie(247, "The Killing", "1956-06-06")]

    def search(query, year=""):
        raise OSError("timed out")

    tmdb.search = search

    code, entries = with_reports(issue(7, body()), reddit=["Unknown [2001]"])

    statuses = {title: entry["status"] for title, entry in entries.items()}
    assert (code, statuses["The Killing"], statuses["Unknown"]) == (0, "reported", "reddit")


@pytest.mark.parametrize(
    ("edited", "kept"),
    [(None, True), ("2026-12-24T09:59:59Z", True), ("2026-12-24T10:00:01Z", False)],
)
def test_report_changed_after_approval_is_left_out(source, with_reports, capsys, edited, kept):
    source.title("movie/Full (2001)", 1, video(FEL))
    source.title("movie/Killing (2001)", 247, video(MEL))

    code, entries = with_reports(issue(12, body(), edited=edited))

    assert (code, "Killing" in entries) == (0, kept)
    warnings = capsys.readouterr().err
    assert ("Report #12 was changed after it was approved" in warnings) != kept


def new(text, **changes):
    return issue(5, text, approved=None, **changes)


SHOWN = "The proof shows FEL for [film 247](https://www.themoviedb.org/movie/247) on TMDB."
WAITS = f"Thank you. {SHOWN} The report now waits for approval."
APPROVED = f"Approved. {SHOWN} The next daily build uses this report."
HIDDEN = f"<!--\n{body('https://www.themoviedb.org/movie/666')}\n-->\n"
LATER = "2026-12-24T10:00:01Z"


@pytest.mark.parametrize(
    ("sent", "said", "action"),
    [
        (new(body()), WAITS, ""),
        (new(body().replace("\n", "\r\n")), WAITS, ""),
        (new(body(proof="dvhe.07.06, BL+FEL+RPU"), edited=LATER), WAITS, ""),
        (new(body(film="The Killing")), "**Film** needs a link", ""),
        (new(body(disc=" ")), "**Disc** is empty", ""),
        (new(body(layer="None")), "**Layer** must be FEL or MEL", ""),
        (new(body(proof="BL+EL+RPU")), "shows neither FEL nor MEL", ""),
        (new(body(proof=HDRPROBE.format("MEL"))), "**Proof** shows MEL", ""),
        (new(body(proof="7.6 (FEL)\n7.6 (MEL)")), "shows FEL and MEL", ""),
        (new(body(proof="7.6 (FEL)\n### Layer\nMEL")), "shows FEL and MEL", ""),
        (new(""), "heading **Film** is missing", ""),
        (new(HIDDEN + body()), "The text has a hidden part", ""),
        (new(body(), state="CLOSED", edited=LATER), "This report is closed", ""),
        (issue(5, body()), APPROVED, "accept"),
        (issue(5, body(), state="CLOSED"), APPROVED, "accept"),
        (issue(5, body(film="")), "cannot be used yet", "undo"),
        (issue(5, body(), state="CLOSED", edited=LATER), "needs approval again", "undo"),
    ],
)
def test_author_is_told_what_happens_next(tmp_path, sent, said, action):
    file, comment = tmp_path / "issue.json", tmp_path / "comment.md"
    file.write_text(json.dumps({"data": {"repository": {"issue": sent}}}))

    command = [sys.executable, "-m", "fel_list.reports", file, comment]
    result = subprocess.run(
        command, check=True, capture_output=True, text=True, cwd=FORM.parents[2]
    )

    assert said in comment.read_text()
    assert result.stdout == f"action={action}\n"
