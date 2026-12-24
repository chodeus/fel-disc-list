"""Read disc reports: GitHub issues made with the "Report a disc" form."""

import json
import re
import sys
from pathlib import Path

APPROVED = "approved"
# The labels of the fields in .github/ISSUE_TEMPLATE/report-a-disc.yml, in the same order.
FIELDS = ("Film", "Disc", "Layer", "Proof")
FILM = re.compile(r"https://(?:www\.)?themoviedb\.org/movie/(\d+)")
LAYER = re.compile(r"\b(FEL|MEL)\b")


class ReportError(ValueError):
    """The report cannot be used; the message tells its author what to correct."""


def _answers(body: str) -> list[str]:
    texts, rest = [], "\n" + body.replace("\r\n", "\n")
    for name in FIELDS:
        text, heading, rest = rest.partition(f"\n### {name}\n")
        if not heading:
            raise ReportError(f"The heading **{name}** is missing.")
        texts.append(text)
    return [" ".join(text.split()) for text in (*texts[1:], rest)]


def read(body: str) -> dict:
    """Return the TMDB id, the disc and its layer."""
    if "<!--" in body:
        raise ReportError("The text has a hidden part. Remove `<!--`.")
    link, disc, layer, proof = _answers(body)
    film = FILM.match(link)
    if not film:
        raise ReportError("**Film** needs a link such as https://www.themoviedb.org/movie/247.")
    if not disc:
        raise ReportError("**Disc** is empty.")
    if layer not in ("FEL", "MEL"):
        raise ReportError("**Layer** must be FEL or MEL.")
    shown = sorted(set(LAYER.findall(proof)))
    if shown != [layer]:
        names = " and ".join(shown) or "neither FEL nor MEL"
        raise ReportError(f"**Layer** says {layer}, but **Proof** shows {names}.")
    return {"tmdb_id": film[1], "disc": disc, "layer": layer}


def _changed(issue: dict) -> bool:
    """Tell whether the text changed after the last approval."""
    events = issue["timelineItems"]["nodes"]
    approvals = [e["createdAt"] for e in events if e["label"]["name"] == APPROVED]
    return (issue["lastEditedAt"] or "") >= max(approvals, default="")


def approved(pages: list[dict]) -> tuple[list[dict], list[str]]:
    """Return the approved reports from GitHub's answer, and why any were left out."""
    reports, problems = [], []
    for page in pages:
        for issue in page["data"]["repository"]["issues"]["nodes"]:
            name = f"Report #{issue['number']}"
            if _changed(issue):
                problems.append(f"{name} was changed after it was approved, so it is left out")
                continue
            try:
                reports.append(read(issue["body"]) | {"name": name, "url": issue["url"]})
            except ReportError as error:
                problems.append(f"{name} is left out: {error}")
    return reports, problems


def answer(issue: dict) -> tuple[str, str]:
    """Return the comment for the author, and what to do: "accept", "undo" or nothing."""
    is_approved = any(label["name"] == APPROVED for label in issue["labels"]["nodes"])
    undo = "undo" if is_approved else ""
    if issue["state"] == "CLOSED" and not is_approved:
        return "This report is closed. Write a comment if you have better proof.", ""
    try:
        report = read(issue["body"])
    except ReportError as error:
        return f"This report cannot be used yet. {error} Please edit the report.", undo
    film = f"[film {report['tmdb_id']}](https://www.themoviedb.org/movie/{report['tmdb_id']})"
    shown = f"The proof shows {report['layer']} for {film} on TMDB."
    if not is_approved:
        return f"Thank you. {shown} The report now waits for approval.", ""
    if _changed(issue):
        return f"{shown} The report changed after approval, so it needs approval again.", undo
    return f"Approved. {shown} The next daily build uses this report.", "accept"


if __name__ == "__main__":
    data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["data"]
    comment, action = answer(data["repository"]["issue"])
    Path(sys.argv[2]).write_text(comment + "\n", encoding="utf-8")
    print(f"action={action}")
