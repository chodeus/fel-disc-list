# FEL disc list

4K Blu-rays whose main film has a Dolby Vision Profile 7 full enhancement layer (FEL).

**[Open the list](https://chodeus.github.io/fel-disc-list/)** · [as JSON](https://chodeus.github.io/fel-disc-list/list.json)

It is built once a day from:

- disc scans in [TheDiscDb](https://github.com/TheDiscDb/data)
- the [r/CoreElecOS list of FEL films](https://www.reddit.com/r/CoreElecOS/comments/1j3lgw2/list_of_dolby_vision_p7fel_films/)

Posters and film ids come from [TMDB](https://www.themoviedb.org/).

| Label on the page | Meaning |
|---|---|
| Disc scan shows FEL | A scan shows FEL on the main film or an episode |
| On the Reddit list | The Reddit post names it; no scan shows a Dolby Vision layer |
| On the Reddit list, but the scanned disc is MEL | The Reddit post names it, but every scan so far shows MEL. Another disc of the film can still be FEL |

The Reddit post drops a FEL film when a better MEL disc comes out, so a film missing there can still
be FEL.

## Use it with Radarr

`https://chodeus.github.io/fel-disc-list/radarr.json` holds every film on the list, without the TV shows
and the films where the scanned disc is MEL.

1. In Radarr, open **Settings → Import Lists**, click **+** and choose **Custom Lists**.
2. Paste the address above into **List URL**.
3. Turn **Enable Automatic Add** off, or Radarr adds more than 1,200 films. Then click **Test** and **Save**.
4. Open **Discover**, click **Refresh Lists**, and add the films that you want.

Leave **Clean Library Level** on *Disabled*: some of its settings delete films that are not on a list.

Radarr cannot tell FEL from other Dolby Vision, so choose the release yourself:

1. Use a quality profile that allows **Remux-2160p**. Streaming versions have no FEL.
2. Look up the film on the [website](https://chodeus.github.io/fel-disc-list/) to see which disc was scanned.
3. Run an **Interactive Search** and choose a remux of that disc.

## More

To run or change it yourself, see [MAINTAINING.md](MAINTAINING.md).

The code is under the [MIT licence](LICENSE). `fel_list/tmdb-logo.svg` is TMDB's own logo and is not.
