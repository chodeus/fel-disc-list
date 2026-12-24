# FEL list reader

This app reads one public post: the
[list of Dolby Vision Profile 7 FEL films](https://www.reddit.com/r/CoreElecOS/comments/1j3lgw2/list_of_dolby_vision_p7fel_films/)
in r/CoreElecOS. Once a day it sends the film titles from that post to the
[FEL disc list](https://github.com/chodeus/fel-disc-list) website, which credits and links the post.

It is made for one purpose and one website. It does not post, comment, vote or send messages.

## What it sends

- The film titles and years in the list.
- How many other lines the list holds, as a number.
- Whether the post was deleted. The website then removes every film that it took from the post.

It never sends user names or any other data about people. See the
[privacy policy](https://github.com/chodeus/fel-disc-list/blob/main/reddit-reader/PRIVACY.md) and the
[terms](https://github.com/chodeus/fel-disc-list/blob/main/reddit-reader/TERMS.md).

## How to use it

1. Install the app in a subreddit that you moderate.
2. The developer stores a GitHub token once: `npx devvit settings set githubToken`. The token needs only
   the "Actions: write" permission on the website's repository.
3. The app then runs every day at 04:17 UTC. To run it at once, a moderator opens the subreddit menu and
   chooses **Update the FEL list now**. A message shows how many films were sent, or what went wrong.

## Fetch Domains

- `api.github.com`: starts the website's build and hands it the film titles, through GitHub's public
  [workflow dispatch API](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event).
