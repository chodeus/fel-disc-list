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


def approved(pages: list[dict]) -> tuple[list[dict], list[str]]:
    """Return the approved reports from GitHub's answer, and why any were left out."""
    reports, problems = [], []
    for page in pages:
        for issue in page["data"]["repository"]["issues"]["nodes"]:
            events = issue["timelineItems"]["nodes"]
            times = [e["createdAt"] for e in events if e["label"]["name"] == APPROVED]
            name, edited = f"Report #{issue['number']}", issue["lastEditedAt"]
            if edited and edited >= max(times, default=""):
                problems.append(f"{name} was changed after it was approved, so it is left out")
                continue
            try:
                reports.append(read(issue["body"]) | {"name": name, "url": issue["url"]})
            except ReportError as error:
                problems.append(f"{name} is left out: {error}")
    return reports, problems


def answer(event: dict) -> tuple[str, str]:
    """Return the comment for the author, and what to do: "accept", "undo" or nothing."""
    issue = event["issue"]
    is_approved = any(label["name"] == APPROVED for label in issue["labels"])
    undo = "undo" if is_approved else ""
    try:
        read(issue["body"] or "")
    except ReportError as error:
        return f"This report cannot be used yet. {error} Please edit the report.", undo
    if not is_approved:
        return "Thank you. The proof matches the layer. The report now waits for approval.", ""
    if event["action"] == "edited" and "body" in event["changes"]:
        return "The report changed after it was approved, so it needs approval again.", undo
    return "Approved. The next daily build uses this report.", "accept"


if __name__ == "__main__":
    comment, action = answer(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    Path(sys.argv[2]).write_text(comment + "\n", encoding="utf-8")
    print(f"action={action}")
