import json
from datetime import date, timedelta

from conftest import FEL, event, old_row, video

FILLER = "Filler [1950]"
TODAY = date.today().isoformat()


def _days_ago(days):
    return (date.today() - timedelta(days)).isoformat()


def _change_last_list(tmp_path, **added):
    """Set `added` on the saved titles; None takes it out, as in a list from before the mark."""
    file = tmp_path / "out" / "list.json"
    entries = json.loads(file.read_text())
    for entry in entries:
        if added.get(entry["title"], "") is None:
            del entry["added"]
        elif entry["title"] in added:
            entry["added"] = added[entry["title"]]
    file.write_text(json.dumps(entries))


def _page_data(tmp_path):
    html = (tmp_path / "out" / "index.html").read_text()
    entries = json.loads(html.split('id="data">')[1].split("</script>")[0])
    return {entry["title"]: entry["added"] for entry in entries}


def test_only_a_title_that_the_last_list_did_not_have_is_new(tmp_path, source, build):
    source.title("movie/First (2001)", 1, video(FEL))
    _, first = build()
    source.title("movie/Scanned (2001)", 2, video(FEL))
    source.title("series/First Show (2001)", 1, video(FEL, "Episode"))

    _, entries = build(reddit=(FILLER, "Listed [2002]"))

    assert first["First"]["added"] == ""
    assert _page_data(tmp_path) == {
        "Filler": "",
        "First": "",
        "First Show": TODAY,
        "Listed": TODAY,
        "Scanned": TODAY,
    }
    assert {title: e["added"] for title, e in entries.items()} == {
        title: added for title, added in _page_data(tmp_path).items() if title != "Filler"
    }


def test_the_mark_keeps_its_first_day_and_ends_after_fourteen_days(tmp_path, source, build, capsys):
    source.title("movie/Last Day (2001)", 1, video(FEL))
    source.title("movie/Over (2001)", 2, video(FEL))
    source.title("movie/Older List (2001)", 3, video(FEL))
    build()
    changes = {"Last Day": _days_ago(13), "Over": _days_ago(14), "Older List": None}
    _change_last_list(tmp_path, **changes)
    capsys.readouterr()

    build()
    after = _page_data(tmp_path)
    build()
    output = capsys.readouterr().out

    assert after == {"Filler": "", "Last Day": _days_ago(13), "Over": "", "Older List": ""}
    assert _page_data(tmp_path) == after
    assert "Titles new on the list since the last run: 0\n" in output


def test_a_film_that_gets_its_tmdb_id_later_is_not_new_again(tmp_path, source, build):
    source.title("movie/First (2001)", 1, video(FEL))
    post = (FILLER, "Nom AKA Name [2002]")
    _, before = build(reddit=post)
    source.title("movie/Name (2002)", 2, video(""))

    _, entries = build(reddit=post)

    assert (before["Name"]["tmdb_id"], entries["Name"]["tmdb_id"]) == ("", "2")
    assert entries["Name"]["added"] == ""


def test_a_changed_reddit_line_of_the_same_film_is_not_new(source, build):
    source.title("movie/First (2001)", 1, video(FEL))
    old = [old_row("Listed", 4)]
    build(old=old, reddit=(FILLER, "Listed [1999]"))

    _, entries = build(old=old, reddit=(FILLER, "Le Listed AKA Listed [1999]"))

    assert entries["Listed"]["editions"][0]["name"] == "Le Listed AKA Listed [1999]"
    assert entries["Listed"]["added"] == ""


def test_films_of_a_post_that_was_hidden_for_a_day_are_not_new(tmp_path, source, build):
    news = tmp_path / "news.txt"
    post = (FILLER, "Listed [2002]", "Other [2003]")
    source.title("movie/First (2001)", 1, video(FEL))
    build(reddit=post)
    _, hidden = build(*event(tmp_path, films="", unread="0", deleted="true"))
    source.title("movie/Scanned (2001)", 2, video(FEL))

    build("--news", str(news), reddit=post)

    assert set(hidden) == {"First"}
    marks = {"Filler": "", "First": "", "Listed": "", "Other": "", "Scanned": TODAY}
    assert _page_data(tmp_path) == marks
    assert news.read_text().startswith("1 title is new on the list.\n")


def test_nothing_of_a_film_stays_once_its_line_left_the_post(tmp_path, source, build):
    source.title("movie/First (2001)", 1, video(FEL))
    build(reddit=(FILLER,))
    build(reddit=(FILLER, "Gone [2002]"))

    build("--accept-drop", reddit=(FILLER,))

    assert set(_page_data(tmp_path)) == {"Filler", "First"}
    files = [file for file in (tmp_path / "out").iterdir() if "Gone" in file.read_text()]
    assert files == []
