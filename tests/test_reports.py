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


def issue(number, text, approved="2026-12-24T10:00:00Z", edited=None):
    events = [{"createdAt": "2026-12-24T09:00:00Z", "label": {"name": "disc report"}}]
    if approved:
        events.append({"createdAt": approved, "label": {"name": "approved"}})
    return {
        "number": number,
        "url": f"https://github.com/chodeus/fel-disc-list/issues/{number}",
        "body": text,
        "lastEditedAt": edited,
        "timelineItems": {"nodes": events},
    }


@pytest.fixture
def with_reports(tmp_path, build):
    def run(*issues, **sources):
        pages = [{"data": {"repository": {"issues": {"nodes": [one]}}}} for one in issues]
        file = tmp_path / "reports.json"
        file.write_text(json.dumps(pages))
        return build("--reports", str(file), **sources)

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
    assert "Report #8 is left out: no details of TMDB film 999" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("edited", "kept"),
    [(None, True), ("2026-12-24T09:59:59Z", True), ("2026-12-24T10:00:01Z", False)],
)
def test_report_changed_after_approval_is_left_out(source, with_reports, capsys, edited, kept):
    source.title("movie/Full (2001)", 1, video(FEL))
    source.title("movie/Killing (2001)", 247, video(MEL))

    code, entries = with_reports(issue(12, body(), edited=edited))

    assert (code, "Killing" in entries) == (0, kept)
    assert ("Report #12 was changed after it was approved" in capsys.readouterr().err) != kept


def event(action, text, *labels, **changes):
    names = [{"name": name} for name in ("disc report", *labels)]
    return {"action": action, "issue": {"body": text, "labels": names}, "changes": changes}


@pytest.mark.parametrize(
    ("payload", "said", "action"),
    [
        (event("opened", body()), "now waits for approval", ""),
        (event("opened", body().replace("\n", "\r\n")), "now waits for approval", ""),
        (event("opened", body(proof="dvhe.07.06, BL+FEL+RPU")), "now waits for approval", ""),
        (event("opened", body(film="The Killing")), "**Film** needs a link", ""),
        (event("opened", body(disc=" ")), "**Disc** is empty", ""),
        (event("opened", body(layer="None")), "**Layer** must be FEL or MEL", ""),
        (event("opened", body(proof="BL+EL+RPU")), "shows neither FEL nor MEL", ""),
        (event("opened", body(proof=HDRPROBE.format("MEL"))), "**Proof** shows MEL", ""),
        (event("opened", body(proof="7.6 (FEL)\n7.6 (MEL)")), "shows FEL and MEL", ""),
        (event("opened", body(proof="7.6 (FEL)\n### Layer\nMEL")), "shows FEL and MEL", ""),
        (event("opened", None), "heading **Film** is missing", ""),
        (event("labeled", body(), "approved"), "next daily build uses this report", "accept"),
        (event("labeled", body(film=""), "approved"), "cannot be used yet", "undo"),
        (event("edited", body(), "approved", body={"from": "x"}), "needs approval again", "undo"),
        (event("edited", body(), "approved", title={"from": "x"}), "next daily build", "accept"),
        (event("edited", body(), body={"from": "x"}), "now waits for approval", ""),
    ],
)
def test_author_is_told_what_happens_next(tmp_path, payload, said, action):
    sent, comment = tmp_path / "event.json", tmp_path / "comment.md"
    sent.write_text(json.dumps(payload))

    command = [sys.executable, "-m", "fel_list.reports", sent, comment]
    result = subprocess.run(
        command, check=True, capture_output=True, text=True, cwd=FORM.parents[2]
    )

    assert said in comment.read_text()
    assert result.stdout == f"action={action}\n"
