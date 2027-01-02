import json

from conftest import FEL, MEL, event, old_row, video


def test_layer_comes_from_the_main_film_not_an_extra(source, build):
    source.title("movie/Full (2001)", 1, video(FEL), video(MEL, "Extra"))
    source.title("movie/Minimal (2001)", 2, video(MEL), video(FEL, "Extra"), video(FEL, None))

    code, entries = build(old=[old_row("Minimal", 2)])

    assert code == 0
    assert entries["Full"]["status"] == "scanned"
    assert entries["Full"]["poster"] == "https://image.tmdb.org/t/p/w342/1.jpg"
    [edition] = entries["Full"]["editions"]
    assert (edition["layer"], edition["date"]) == ("FEL", "2024-05-06")
    assert edition["audio"] == ["TrueHD Atmos 7.1 (English)"]
    assert entries["Minimal"]["status"] == "check"


def test_title_without_fel_needs_the_old_list_to_be_kept(source, build):
    source.title("movie/Full (2001)", 1, video(FEL))
    source.title("movie/Minimal (2001)", 2, video(MEL))

    _, entries = build(old=[old_row("Only Listed", 3), old_row("Only Listed: Extended", 3)])

    assert set(entries) == {"Full", "Only Listed"}
    listed = entries["Only Listed"]
    assert (listed["status"], listed["year"]) == ("old", "1999")
    assert listed["poster"] == "../local/posters/3.jpg"
    assert [e["name"] for e in listed["editions"]] == ["Only Listed", "Only Listed: Extended"]


def test_editions_of_one_film_keep_their_own_layer(source, build):
    source.title("movie/Both (2001)", 1, video(MEL), edition="a-4k")
    source.title("movie/Both (2001)", 1, video(FEL), edition="b-4k")
    shared = {"releasePath": "movie/Both (2001)/b-4k", "disc": "disc01"}
    source.write("movie/Both (2001)/c-steelbook/disc01.ref", shared)

    _, entries = build()

    layers = {edition["name"]: edition["layer"] for edition in entries["Both"]["editions"]}
    assert layers == {"a-4k": "MEL", "b-4k": "FEL", "c-steelbook": "FEL"}
    assert entries["Both"]["status"] == "scanned"


def test_episodes_count_and_tv_does_not_mix_with_films(source, build):
    source.title("series/Show (2001)", 7, video(FEL, "Episode"))

    _, entries = build(old=[old_row("Film With The Same Number", 7)])

    assert (entries["Show"]["type"], entries["Show"]["status"]) == ("tv", "scanned")
    assert entries["Film With The Same Number"]["status"] == "old"


def test_new_disc_is_reported_on_the_next_run(source, build, capsys):
    source.title("movie/First (2001)", 1, video(FEL))
    build()
    source.title("movie/Second (2001)", 2, video(FEL))
    capsys.readouterr()

    code, entries = build()

    assert code == 0
    assert set(entries) == {"First", "Second"}
    assert "New FEL scans and reports since the last run: Second\n" in capsys.readouterr().out


def test_discord_post_names_the_titles_that_gained_a_fel_scan(tmp_path, source, build):
    news = tmp_path / "news.txt"
    post = ("Filler [1950]", "Listed [2001]")
    source.title("movie/First (2001)", 1, video(FEL))
    source.title("movie/Listed (2001)", 2, video(MEL))
    build("--news", str(news), reddit=post)
    with_no_earlier_list = news.read_text()
    source.title("movie/Listed (2001)", 2, video(FEL))
    source.title("series/First (2001)", 1, video(FEL, "Episode"))
    source.title("movie/Odd (2001)", 3, video(FEL))
    odd = {"Title": r"A\B*C_D~E`F|G[H]I<J>K", "Year": 2001}
    source.write("movie/Odd (2001)/metadata.json", odd)

    code, _ = build("--news", str(news), reddit=post)

    assert (code, with_no_earlier_list) == (0, "")
    assert news.read_text() == (
        "2 titles are new on the list.\n\n"
        "A disc scan or report now shows FEL for 3 titles:\n"
        r"- A\\B\*C\_D\~E\`F\|G\[H\]I\<J\>K (2001)"
        "\n- First (2001)\n- Listed (2001)"
    )


def test_discord_post_counts_the_new_reddit_films_and_never_names_them(tmp_path, source, build):
    news = tmp_path / "news.txt"
    source.title("movie/First (2001)", 1, video(FEL))
    build()
    source.title("movie/Minimal (2001)", 2, video(MEL))

    code, entries = build("--news", str(news), reddit=("Filler [1950]", "Minimal [2001]"))
    one_new = news.read_text()
    source.title("movie/Plain (2001)", 3, video(""))
    post = ("Filler [1950]", "Minimal [2001]", "Plain [2001]", "Unknown [2002]")
    build("--news", str(news), reddit=post)

    assert (code, one_new) == (0, "1 title is new on the list.")
    assert news.read_text() == "2 titles are new on the list."
    assert (entries["Minimal"]["status"], entries["Minimal"]["tmdb_id"]) == ("check", "2")


def test_discord_post_has_no_count_when_a_listed_title_gains_a_scan(tmp_path, source, build):
    news = tmp_path / "news.txt"
    post = ("Filler [1950]", "Listed [2001]")
    source.title("movie/First (2001)", 1, video(FEL))
    source.title("movie/Listed (2001)", 2, video(MEL))
    build(reddit=post)
    source.title("movie/Listed (2001)", 2, video(FEL))

    _, entries = build("--news", str(news), reddit=post)

    assert news.read_text() == "A disc scan or report now shows FEL for 1 title:\n- Listed (2001)"
    assert entries["Listed"]["added"] == ""


def test_discord_post_names_one_title_and_is_empty_on_the_next_build(tmp_path, source, build):
    news = tmp_path / "news.txt"
    source.title("movie/First (2001)", 1, video(FEL))
    build()
    source.title("movie/Second (2001)", 2, video(FEL))

    build("--news", str(news))
    one_new = news.read_text()
    build("--news", str(news))

    assert one_new == (
        "1 title is new on the list.\n\n"
        "A disc scan or report now shows FEL for 1 title:\n- Second (2001)"
    )
    assert news.read_text() == ""


def test_discord_post_names_twenty_titles_and_counts_the_rest(tmp_path, source, build):
    news = tmp_path / "news.txt"
    source.title("movie/First (2001)", 1, video(FEL))
    build()
    for number in range(10, 32):
        source.title(f"movie/Later {number} (2001)", number, video(FEL))

    build("--news", str(news))

    lines = news.read_text().split("\n")
    assert lines[:2] == ["22 titles are new on the list.", ""]
    lines = lines[2:]
    assert len(lines) == 22
    assert (lines[0], lines[1], lines[20]) == (
        "A disc scan or report now shows FEL for 22 titles:",
        "- Later 10 (2001)",
        "- Later 29 (2001)",
    )
    assert lines[21] == "and 2 more"


def test_post_that_cannot_be_written_stops_the_run_before_the_list_changes(
    tmp_path, source, build, capsys
):
    source.title("movie/First (2001)", 1, video(FEL))
    build()
    source.title("movie/Second (2001)", 2, video(FEL))

    code, entries = build("--news", str(tmp_path / "missing" / "news.txt"))
    errors = capsys.readouterr().err

    assert (code, set(entries)) == (1, {"First"})
    assert "Stopped, the last good files are unchanged" in errors


def test_unreadable_file_is_named_and_the_rest_still_builds(source, build, capsys):
    source.title("movie/Good (2001)", 1, video(FEL))
    source.write("movie/Bad (2001)/2024-4k/disc01.json", "{")

    code, entries = build()

    assert (code, set(entries)) == (0, {"Good"})
    assert "Bad (2001)/2024-4k/disc01.json: not readable" in capsys.readouterr().err


def test_big_drop_keeps_the_last_good_files(tmp_path, source, build, capsys):
    source.title("movie/First (2001)", 1, video(FEL))
    source.title("movie/Second (2001)", 2, video(FEL))
    build()
    page = (tmp_path / "out" / "index.html").read_text()
    source.title("movie/Second (2001)", 2, video("HEVC Video"))

    code, entries = build()

    assert (code, set(entries)) == (1, {"First", "Second"})
    assert (tmp_path / "out" / "index.html").read_text() == page
    assert "fell from 2 to 1" in capsys.readouterr().err
    code, entries = build("--accept-drop")
    assert (code, set(entries)) == (0, {"First"})


def test_source_that_cannot_be_read_stops_the_run(tmp_path, source, build, capsys):
    source.title("movie/First (2001)", 1, video(FEL))
    build()

    missing = (tmp_path / "gone").as_uri()
    code, entries = build("--source", missing, "--accept-drop")

    assert (code, set(entries)) == (1, {"First"})
    assert "git fetch" in capsys.readouterr().err


def test_title_cannot_close_the_page_script(tmp_path, source, build):
    source.title("movie/First (2001)", 1, video(FEL))
    name = "</script><b>x"

    build(old=[old_row(name, 2)])

    html = (tmp_path / "out" / "index.html").read_text()
    block = html.split('id="data">')[1].split("</script>")[0]
    assert name in [entry["title"] for entry in json.loads(block)]


def test_reddit_film_takes_its_scan_and_old_details(source, build):
    source.title("movie/Boy and Heron (2001)", 1, video(FEL))
    source.title("movie/Minimal (2001)", 2, video(MEL))
    source.title("movie/No Layer (2001)", 3, video("HEVC Video"))
    post = [
        "Kimi AKA The Boy & Héron [2002]",
        "Minimal [2001]",
        "No Layer [2001]",
        "The Listed [1999]",
    ]

    _, entries = build(old=[old_row("Listed", 4)], reddit=post)

    statuses = {title: (e["status"], e["tmdb_id"]) for title, e in entries.items()}
    assert statuses == {
        "Boy and Heron": ("scanned", "1"),
        "Minimal": ("check", "2"),
        "No Layer": ("reddit", "3"),
        "Listed": ("reddit", "4"),
    }
    assert [e["source"] for e in entries["Listed"]["editions"]] == [
        "Reddit list",
        "Old list (FEL.txt)",
    ]


def test_reddit_remake_is_not_matched_to_the_older_film(source, build):
    source.title("movie/Full (2001)", 1, video(FEL))

    _, entries = build(
        old=[old_row("Corn", 5)], reddit=["Corn [2020]", "Yuan AKA Second Name [1980]"]
    )

    assert set(entries) == {"Full", "Corn", "Second Name"}
    assert (entries["Second Name"]["tmdb_id"], entries["Second Name"]["year"]) == ("", "1980")


def test_reddit_remake_and_older_film_are_both_kept(tmp_path, source, build):
    source.title("movie/Full (2001)", 1, video(FEL))

    build(old=[old_row("Corn", 5)], reddit=["Corn [2020]"])

    saved = json.loads((tmp_path / "out" / "list.json").read_text())
    corn = [(e["year"], e["status"]) for e in saved if e["title"] == "Corn"]
    assert corn == [("1999", "old"), ("2020", "reddit")]


def test_radarr_file_holds_only_films_with_an_id_that_a_scan_or_reddit_names(
    tmp_path, source, build
):
    source.title("movie/Full (2001)", 1, video(FEL))
    source.title("movie/Listed (2002)", 2, video(MEL))
    source.title("series/Show (2003)", 3, video(FEL, "Episode"))

    _, entries = build(old=[old_row("Corn", 5)], reddit=["Listed [2002]", "Nowhere [2004]"])

    assert {t: (e["type"], e["status"], e["tmdb_id"]) for t, e in entries.items()} == {
        "Full": ("movie", "scanned", "1"),
        "Listed": ("movie", "check", "2"),
        "Show": ("tv", "scanned", "3"),
        "Corn": ("movie", "old", "5"),
        "Nowhere": ("movie", "reddit", ""),
    }
    assert json.loads((tmp_path / "out" / "radarr.json").read_text()) == [{"id": 1}]


def test_radarr_file_holds_the_films_that_only_reddit_names(tmp_path, source, build):
    source.title("movie/Full (2001)", 1, video(FEL))
    source.title("movie/Plain (2002)", 2, video(""))

    _, entries = build(reddit=["Plain [2002]"])

    assert entries["Plain"]["status"] == "reddit"
    assert json.loads((tmp_path / "out" / "radarr.json").read_text()) == [{"id": 1}, {"id": 2}]


def test_unreadable_reddit_line_is_named(source, build, capsys):
    source.title("movie/Full (2001)", 1, video(FEL))

    code, entries = build(reddit=["Good [2001]", "Bad line"])

    assert (code, set(entries)) == (0, {"Full", "Good"})
    assert "cannot read the line 'Bad line'" in capsys.readouterr().err


def test_shorter_or_empty_reddit_post_stops_the_run(source, build, capsys):
    source.title("movie/Full (2001)", 1, video(FEL))
    build(reddit=["One [2001]", "Two [2002]"])

    assert build(reddit=["One [2001]"])[0] == 1
    assert "titles on the Reddit list fell from 2 to 1" in capsys.readouterr().err
    code, entries = build("--accept-drop", reddit=["Log in to Reddit"])
    assert (code, set(entries)) == (1, {"Full", "One", "Two"})
    assert "no films" in capsys.readouterr().err


def test_films_sent_by_the_reddit_app_replace_the_pasted_post(tmp_path, source, build, capsys):
    source.title("movie/Full (2001)", 1, video(FEL))
    sent = event(tmp_path, films="Full [2001]\nSent [2002]", unread="2", deleted="false")

    code, entries = build(*sent, reddit=["Pasted [2003]"])

    assert (code, set(entries)) == (0, {"Full", "Sent"})
    assert [e["source"] for e in entries["Full"]["editions"]] == ["TheDiscDb", "Reddit list"]
    assert "the app could not read 2 lines" in capsys.readouterr().err


def test_deleted_post_takes_its_films_off_the_page(tmp_path, source, build, capsys):
    source.title("movie/Full (2001)", 1, video(FEL))
    build(reddit=["Full [2001]", "Only Reddit [2002]"])

    code, entries = build(*event(tmp_path, films="", unread="0", deleted="true"))

    assert (code, set(entries)) == (0, {"Full"})
    assert [e["source"] for e in entries["Full"]["editions"]] == ["TheDiscDb"]
    assert "Only Reddit" not in (tmp_path / "out" / "index.html").read_text()
    assert "the Reddit post was deleted" in capsys.readouterr().err


def test_deleted_post_does_not_hide_a_drop_in_the_scans(tmp_path, source, build, capsys):
    source.title("movie/Full (2001)", 1, video(FEL))
    build()
    source.title("movie/Full (2001)", 1, video(MEL))

    code, entries = build(*event(tmp_path, films="", unread="0", deleted="true"))

    assert (code, set(entries)) == (1, {"Full"})
    assert "titles with a FEL scan fell from 1 to 0" in capsys.readouterr().err


def test_build_started_without_films_keeps_the_last_good_files(tmp_path, source, build, capsys):
    source.title("movie/Full (2001)", 1, video(FEL))
    build(reddit=["Only Reddit [2002]"])

    code, entries = build(*event(tmp_path))

    assert (code, set(entries)) == (1, {"Full", "Only Reddit"})
    assert "the Reddit app sent no films" in capsys.readouterr().err


def test_old_list_can_be_left_out(source, build):
    source.title("movie/Full (2001)", 1, video(FEL))

    _, entries = build("--without-old", old=[old_row("Only Listed", 3)])

    assert set(entries) == {"Full"}
