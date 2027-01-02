import io
import json
import urllib.request
from email.message import Message
from urllib.parse import parse_qs, urlsplit
from urllib.response import addinfourl

import pytest
from conftest import FEL, video


def movie(tmdb_id, title, released, votes=500, original="", others=()):
    return {
        "id": tmdb_id,
        "title": title,
        "original_title": original or title,
        "release_date": released,
        "poster_path": f"/{tmdb_id}.jpg",
        "vote_count": votes,
        "alternative_titles": {
            "titles": [{"iso_3166_1": "US", "title": name, "type": ""} for name in others]
        },
    }


class FakeTmdb(urllib.request.HTTPSHandler):
    """Answers like api.themoviedb.org: a search leaves out the alternative titles."""

    def __init__(self):
        super().__init__()
        self.movies, self.calls = [], []

    def https_open(self, request):
        address = urlsplit(request.full_url)
        query = {key: values[0] for key, values in parse_qs(address.query).items()}
        self.calls.append((address.path, query))
        if request.get_header("Authorization") != "Bearer good":
            return self.answer(request, 401, {"status_code": 7, "success": False})
        if address.path == "/3/search/movie":
            return self.answer(request, 200, {"page": 1, "results": self.search(**query)})
        wanted = address.path.removeprefix("/3/movie/")
        return self.answer(request, 200, next(m for m in self.movies if str(m["id"]) == wanted))

    def search(self, query, year=""):
        return [
            {key: value for key, value in m.items() if key != "alternative_titles"}
            for m in self.movies
            if m["release_date"].startswith(year) and query.casefold() in json.dumps(m).casefold()
        ]

    def answer(self, request, code, body):
        reply = addinfourl(io.BytesIO(json.dumps(body).encode()), Message(), request.full_url, code)
        reply.msg = "Unauthorized" if code == 401 else "OK"
        return reply


@pytest.fixture
def tmdb(monkeypatch, tmp_path, source):
    fake = FakeTmdb()
    monkeypatch.setattr(urllib.request, "_opener", urllib.request.build_opener(fake))
    (tmp_path / "token.txt").write_text("good\n")
    source.title("movie/Full (2001)", 1, video(FEL))
    return fake


def test_film_takes_the_id_title_and_poster_of_the_right_year(tmdb, build):
    tmdb.movies = [movie(10, "Corn", "1984-03-09", 9000), movie(20, "Corn", "2020-10-23", 90)]

    _, entries = build(reddit=["Maïs AKA Corn [2020]"])

    corn = entries["Corn"]
    assert (corn["tmdb_id"], corn["year"], corn["status"]) == ("20", "2020", "reddit")
    assert corn["poster"] == "https://image.tmdb.org/t/p/w342/20.jpg"


def test_discord_post_never_names_a_film_that_only_the_reddit_post_names(tmp_path, tmdb, build):
    news = tmp_path / "news.txt"
    tmdb.movies = [movie(20, "Corn", "2020-10-23")]
    build()

    code, entries = build("--news", str(news), reddit=["Filler [1950]", "Corn [2020]"])

    assert (code, news.read_text()) == (0, "1 title is new on the list.")
    assert (entries["Corn"]["status"], entries["Corn"]["tmdb_id"]) == ("reddit", "20")


def test_film_is_found_by_an_alternative_title(tmdb, build):
    tmdb.movies = [movie(30, "Peninsula", "2020-07-15", others=["Train to Busan 2"])]

    _, entries = build(reddit=["Train to Busan 2 [2020]"])

    assert entries["Peninsula"]["tmdb_id"] == "30"


def test_unknown_film_of_the_same_name_does_not_block_the_match(tmdb, build):
    tmdb.movies = [movie(40, "Flight", "2012-10-02", 7000), movie(41, "Flight", "2012-01-01", 2)]

    _, entries = build(reddit=["Flight [2012]"])

    assert entries["Flight"]["tmdb_id"] == "40"


def test_two_well_known_films_of_one_name_are_reported_not_guessed(tmdb, build, capsys):
    tmdb.movies = [movie(50, "Bug", "2006-05-19", 900), movie(51, "Bug", "2006-01-01", 400)]

    code, entries = build(reddit=["Bug [2006]"])

    assert (code, entries["Bug"]["tmdb_id"]) == (0, "")
    assert "TMDB: no clear match for Bug [2006]" in capsys.readouterr().err


def test_film_with_a_fixed_id_gets_its_details(tmdb, build):
    tmdb.movies = [movie(765, "Evil Dead II", "1987-03-13")]

    _, entries = build(reddit=["Evil Dead II AKA Evil Dead 2: Dead by Dawn [1987]"])

    assert entries["Evil Dead II"]["poster"].endswith("/765.jpg")
    assert [path for path, _ in tmdb.calls if path != "/3/search/movie"] == ["/3/movie/765"]


def test_answers_are_kept_until_they_are_too_old(tmp_path, tmdb, build):
    tmdb.movies = [movie(20, "Corn", "2020-10-23")]
    build(reddit=["Corn [2020]"])
    tmdb.calls.clear()

    assert build(reddit=["Corn [2020]"])[1]["Corn"]["tmdb_id"] == "20"
    assert tmdb.calls == []

    cache = tmp_path / "tmdb.json"
    saved = json.loads(cache.read_text())
    saved["Corn [2020]"]["date"] = "2020-01-01"
    cache.write_text(json.dumps(saved))
    build(reddit=["Corn [2020]"])
    assert tmdb.calls


def test_answers_go_when_their_line_leaves_the_post(tmp_path, tmdb, build):
    tmdb.movies = [movie(20, "Corn", "2020-10-23"), movie(40, "Flight", "2012-10-02")]
    build(reddit=["Corn [2020]", "Flight [2012]"])

    build(reddit=["Flight [2012]"])

    assert "Corn" not in (tmp_path / "tmdb.json").read_text()
    assert "Flight [2012]" in (tmp_path / "tmdb.json").read_text()


def test_refused_token_keeps_saved_films_and_is_not_printed(tmp_path, tmdb, build, capsys):
    tmdb.movies = [movie(20, "Corn", "2020-10-23"), movie(40, "Flight", "2012-10-02")]
    build(reddit=["Corn [2020]"])
    (tmp_path / "token.txt").write_text("secret-but-wrong")

    code, entries = build(reddit=["Corn [2020]", "Flight [2012]"])

    assert (code, entries["Corn"]["tmdb_id"], entries["Flight"]["tmdb_id"]) == (0, "20", "")
    output = "".join(capsys.readouterr())
    assert "TMDB stopped answering (HTTP Error 401: Unauthorized)" in output
    assert "films left for the next run: 1" in output
    assert "secret-but-wrong" not in output


def test_missing_token_says_how_many_films_wait(tmp_path, tmdb, build, capsys):
    (tmp_path / "token.txt").unlink()

    code, entries = build(reddit=["Corn [2020]", "Flight [2012]"])

    assert (code, entries["Corn"]["tmdb_id"], tmdb.calls) == (0, "", [])
    assert "no TMDB token; films without a poster or link: 2" in capsys.readouterr().err
