import json
import subprocess

import pytest

from fel_list.__main__ import main

FEL = "MpegH HEVC Main10@L5.1 (dvhe.07.06 BL+FEL+RPU)"
MEL = "MpegH HEVC Main10@L5.1 (dvhe.07.06 BL+MEL+RPU)"


def video(name, item="MainMovie"):
    audio = {
        "Name": "TrueHD Atmos",
        "Type": "Audio",
        "AudioType": "Surround 7.1",
        "Language": "English",
    }
    return {
        "Item": {"Type": item} if item else None,
        "Tracks": [{"Name": name, "Type": "Video"}, audio],
    }


class Source:
    """A real git repository laid out like TheDiscDb."""

    def __init__(self, root):
        self.root = root
        self.git("init", "-q", "--template=", "-b", "main")
        self.git("config", "uploadpack.allowFilter", "true")
        self.git("config", "uploadpack.allowAnySHA1InWant", "true")

    def git(self, *args):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run(["git", "-C", self.root, *identity, *args], check=True, capture_output=True)

    def write(self, path, content):
        file = self.root / "data" / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content if isinstance(content, str) else json.dumps(content), "utf-8-sig")

    def title(self, folder, tmdb_id, *titles, edition="2024-4k"):
        self.write(f"{folder}/metadata.json", {"Title": folder.split("/")[1][:-7], "Year": 2001})
        self.write(f"{folder}/tmdb.json", {"id": tmdb_id, "poster_path": f"/{tmdb_id}.jpg"})
        release = {"Title": edition, "ReleaseDate": "2024-05-06T00:00:00-07:00"}
        self.write(f"{folder}/{edition}/release.json", release)
        self.write(f"{folder}/{edition}/disc01.json", {"Format": "UHD", "Titles": list(titles)})

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "data")


def old_row(title, tmdb_id, **changes):
    row = {
        "movie_title": title,
        "media_type": "movie",
        "tmdb_id": str(tmdb_id),
        "imdb_id": "Unknown",
        "release_date": "1999-01-02",
        "bluray_release_date": "Unknown",
        "audio_formats": "Unknown",
        "poster_path": f"data/posters/{tmdb_id}.jpg",
        "source_label": "FEL.txt",
        "source_url": "https://example.invalid/list",
    }
    return row | changes


@pytest.fixture
def source(tmp_path):
    root = tmp_path / "source"
    root.mkdir()
    return Source(root)


@pytest.fixture
def build(tmp_path, source):
    def run(*extra, old=(), reddit=("Filler [1950]",)):
        source.commit()
        post = tmp_path / "post.txt"
        post.write_text("Intro [1999]\n\nList of P7-FEL films:\n\n" + "\n\n".join(reddit) + "\n")
        old_file = tmp_path / "old.json"
        old_file.write_text(json.dumps(list(old)))
        places = [
            "--old",
            old_file,
            "--reddit",
            post,
            "--out",
            tmp_path / "out",
            "--cache",
            tmp_path / "cache",
        ]
        code = main([*map(str, places), "--source", source.root.as_uri(), *extra])
        saved = tmp_path / "out" / "list.json"
        entries = json.loads(saved.read_text()) if saved.exists() else []
        return code, {e["title"]: e for e in entries if e["title"] != "Filler"}

    return run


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
    assert "New FEL scans since the last run: Second\n" in capsys.readouterr().out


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


def test_old_list_can_be_left_out(source, build):
    source.title("movie/Full (2001)", 1, video(FEL))

    _, entries = build("--without-old", old=[old_row("Only Listed", 3)])

    assert set(entries) == {"Full"}
