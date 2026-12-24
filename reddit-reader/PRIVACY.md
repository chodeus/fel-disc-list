# Privacy policy of the FEL list reader

Last changed: 2026-12-24

The app collects no data about people: not about the author of the post, the moderators who use the app,
or anybody else on Reddit.

**What it reads.** One public Reddit post that lists films on 4K Blu-ray.

**What it sends.** Once a day, to GitHub: the film titles and years in the post, the number of other
lines, and whether the post was deleted. It sends no user names and no comments.

**What happens to it.** GitHub builds the website from the titles. The build looks titles up on
[TMDB](https://www.themoviedb.org) to find each film's poster. The titles are not sold, used for
advertising, or used to train AI models.

**How long it stays.** The website shows the titles while they are in the post. A title that leaves the
post is removed at the next daily build, unless a disc scan also lists the film. When the post is
deleted, all titles that came only from it are removed at the next daily build. GitHub's temporary build
files are deleted within 7 days and its build logs within 30 days.

**The website.** It sets no cookies and has no analytics. GitHub hosts it and TMDB serves its posters, so
both receive the visitor's IP address, under their own privacy policies.

**Questions or removal.** Open an issue at <https://github.com/chodeus/fel-disc-list/issues>.
