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


def event(tmp_path, **inputs):
    """Return the options for a build that the Reddit app started."""
    file = tmp_path / "event.json"
    file.write_text(json.dumps({"inputs": inputs or None}))
    return "--event", str(file)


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
            "--tmdb-token",
            tmp_path / "token.txt",
            "--tmdb-cache",
            tmp_path / "tmdb.json",
        ]
        code = main([*map(str, places), "--source", source.root.as_uri(), *extra])
        saved = tmp_path / "out" / "list.json"
        entries = json.loads(saved.read_text()) if saved.exists() else []
        return code, {e["title"]: e for e in entries if e["title"] != "Filler"}

    return run
