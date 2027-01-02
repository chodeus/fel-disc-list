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
- When the post is deleted, the next build removes its films. When it is back, they return without a
  "New" mark and are not counted in the Discord message.
- A title that was not on the list at the last good build gets the mark "New" on the page for 14 days.
  `added` in `list.json` holds its first day, and is empty after that.
- One Discord message gives the number of these new titles. It also names the titles that have a FEL
  disc scan or an approved FEL report now, and had neither at the last good build, up to 20 of them. A
  title that is on the page only because the Reddit post names it is counted but never named: it must
  leave when its line leaves the post, and a message stays. A day with none of these sends nothing. The
  message needs the repository secret `DISCORD_WEBHOOK_URL`; without it nothing is sent.
- The first build after the caches were deleted sends nothing and removes every "New" mark: it has no
  earlier list to compare with.
- The message does not wait for the page, so it can come a minute before the page shows the titles,
  and it is sent when the publish fails too. When the job `notify` fails, choose "Re-run failed jobs":
  the message then goes out once. Do not choose "Re-run all jobs" and do not wait for the next daily
  build: the job `build` has saved the new list, so a later build has nothing to send for those titles.
- Except after a deleted post, a title that drops out of one build and comes back in a later one is new
  again, and is named again when it has FEL.
- `late.yml` fails once a week when no run of `build.yml` has passed for more than three days.

`npm run dev` in `reddit-reader/` uploads the app, and sends any new domain in `devvit.json` to Reddit for
review.

The old list and `local/posters/` come from a project with no licence, so git ignores `local/`: do not
publish them, or an `out/` built from them, without the owner's permission.
