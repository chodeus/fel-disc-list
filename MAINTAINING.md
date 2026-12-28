# Running and maintaining the list

```sh
uv run python -m fel_list
```

This writes `out/index.html`, `out/list.json` and `out/radarr.json` from three sources. It needs no
account; a free TMDB token is optional.

- The newest disc scans from [TheDiscDb](https://github.com/TheDiscDb/data) (MIT).
- `local/reddit-post.txt`: a copy of the top post of the
  [r/CoreElecOS thread](https://www.reddit.com/r/CoreElecOS/comments/1j3lgw2/list_of_dolby_vision_p7fel_films/).
  `fel_list/reddit_ids.json` holds the TMDB ids of films that the post spells differently.
- `local/old-list.json`: the old list. Use `--without-old` to leave it out. Films that only it names get the
  status `old`, which the website never shows.

Films that only the Reddit post names get their id and poster from TMDB. Copy the *API Read Access
Token* from your [TMDB API settings](https://www.themoviedb.org/settings/api) into
`local/tmdb-token.txt`. Without it these films stay on the page with no poster or link. TMDB's terms
allow its data to be kept for six months, so saved answers in `.cache/tmdb.json` expire after 150 days.
When TMDB has no clear match, the run names the film: add its id to `fel_list/reddit_ids.json`.

If the number of titles from the scans or from Reddit falls by more than 5%, the run stops and keeps
the last good files. Use `--accept-drop` when the fall is real.

## Disc reports

The form in `.github/ISSUE_TEMPLATE/` makes an issue with the label `disc report`. `report.yml` checks that the
proof matches the layer, and answers in a comment. The repository needs both labels, `disc report` and
`approved`: GitHub leaves out a label that does not exist, and then the report gets no answer.

- To accept a report, open its film link, read the proof, and add the label `approved`. The issue closes
  and the next build uses it.
- To refuse a report, close the issue.
- To take a report back, remove the label `approved`.
- When the text changes after approval, the label goes and the issue opens again.

To use the reports in a run on your own computer, save them first:

```sh
gh api graphql --paginate --slurp -F query=@.github/reports.graphql \
  -f operationName=Approved -F owner='{owner}' -F repo='{repo}' > local/reports.json
uv run python -m fel_list --reports local/reports.json
```

## Daily run

[`reddit-reader/`](reddit-reader/README.md) is a Reddit app. Once a day it reads the post and starts
`.github/workflows/build.yml` with the film titles. That workflow builds the page with `--without-old`
and publishes it with GitHub Pages. It needs the repository secret `TMDB_TOKEN`.

- A build that fails, or finds more than 5% fewer titles, leaves the last page online. When the fall is
  real, delete the repository's Actions caches and run again.
- When the post is deleted, the next build removes its films.
- Titles that the last good build did not have go into one Discord message, which names up to 20 of
  them. It needs the repository secret `DISCORD_WEBHOOK_URL`; without it nothing is sent. The first
  build after the caches were deleted sends nothing: it has no earlier list to compare with.
- When the Discord message fails the run is red, but the page does not depend on it: run the failed
  job again to send it.
- `late.yml` fails once a week when no run of `build.yml` has passed for more than three days.

`npm run dev` in `reddit-reader/` uploads the app, and sends any new domain in `devvit.json` to Reddit for
review.

The old list and `local/posters/` come from a project with no licence, so git ignores `local/`: do not
publish them, or an `out/` built from them, without the owner's permission.
