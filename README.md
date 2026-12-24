# FEL disc list

4K Blu-rays whose main film has a Dolby Vision Profile 7 full enhancement layer (FEL).

```sh
uv run python -m fel_list
```

This writes `out/index.html` and `out/list.json` from three sources. It needs no account; a free TMDB
token is optional.

- The newest disc scans from [TheDiscDb](https://github.com/TheDiscDb/data) (MIT).
- `local/reddit-post.txt`: a copy of the top post of the
  [r/CoreElecOS thread](https://www.reddit.com/r/CoreElecOS/comments/1j3lgw2/list_of_dolby_vision_p7fel_films/).
  `fel_list/reddit_ids.json` holds the TMDB ids of films that the post spells differently.
- `local/old-list.json`: the old list. Use `--without-old` to leave it out.

Films that only the Reddit post names get their id and poster from TMDB. Copy the *API Read Access
Token* from your [TMDB API settings](https://www.themoviedb.org/settings/api) into
`local/tmdb-token.txt`. Without it these films stay on the page with no poster or link. TMDB's terms
allow its data to be kept for six months, so saved answers in `.cache/tmdb.json` expire after 150 days.
When TMDB has no clear match, the run names the film: add its id to `fel_list/reddit_ids.json`.

| Status | Meaning |
|---|---|
| `scanned` | A disc scan shows FEL on the main film or an episode |
| `reddit` | The Reddit post names it; no scan shows a Dolby Vision layer |
| `old` | Only the old list names it |
| `check` | A list names it, but every scan shows MEL |

The Reddit post drops a FEL film when a better MEL disc comes out, so a film missing there can still
be FEL.

If the number of titles from the scans or from Reddit falls by more than 5%, the run stops and keeps
the last good files. Use `--accept-drop` when the fall is real.

## Daily run

[`reddit-reader/`](reddit-reader/README.md) is a Reddit app. Once a day it reads the post and starts
`.github/workflows/build.yml` with the film titles. That workflow builds the page with `--without-old`
and publishes it with GitHub Pages. It needs the repository secret `TMDB_TOKEN`.

- A run that fails, or finds more than 5% fewer titles, leaves the last page online. When the fall is
  real, delete the repository's Actions caches and run again.
- When the post is deleted, the next build removes its films.
- `late.yml` fails once a week when the last good build is more than three days old.

`npm run dev` in `reddit-reader/` uploads the app, and sends any new domain in `devvit.json` to Reddit for
review.

`fel_list/tmdb-logo.svg` is TMDB's own logo and is not under this repository's licence.

The old list and `local/posters/` come from a project with no licence, so git ignores `local/`: do not
publish them, or an `out/` built from them, without the owner's permission.
