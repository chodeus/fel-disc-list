# FEL disc list

4K Blu-rays whose main film has a Dolby Vision Profile 7 full enhancement layer (FEL).

**[Open the list](https://chodeus.github.io/fel-disc-list/)** · [as JSON](https://chodeus.github.io/fel-disc-list/list.json)

It is built once a day from:

- disc scans in [TheDiscDb](https://github.com/TheDiscDb/data)
- the [r/CoreElecOS list of FEL films](https://www.reddit.com/r/CoreElecOS/comments/1j3lgw2/list_of_dolby_vision_p7fel_films/)
- [disc reports](#report-a-disc) from people who checked a disc themselves

Posters and film ids come from [TMDB](https://www.themoviedb.org/).

| Label on the page | Meaning |
|---|---|
| Disc scan shows FEL | A scan shows FEL on the main film or an episode |
| Reported FEL | No scan shows FEL, but a person checked a disc and showed the proof |
| On the Reddit list | The Reddit post names it; no scan or report shows a Dolby Vision layer |
| On the Reddit list, but the checked disc is MEL | The Reddit post names it, but every scan and report so far shows MEL. Another disc of the film can still be FEL |
| New | The title came onto the list in the last 14 days. Sort by *Newest on the list first* to see these together |

The Reddit post drops a FEL film when a better MEL disc comes out, so a film missing there can still
be FEL.

## Report a disc

FEL or MEL belongs to a disc, not to a film. If you know which one a disc has,
[report it](https://github.com/chodeus/fel-disc-list/issues/new?template=report-a-disc.yml). You need a free
GitHub account.

1. Check the disc, or a remux of it, with [hdrprobe](https://github.com/matthane/hdrprobe):
   `hdrprobe --sections dv movie.mkv`. MakeMKV and dovi_tool also work. MediaInfo does not: it cannot
   tell FEL from MEL.
2. Fill in the form: the film, the disc, FEL or MEL, and the output as proof.
3. After approval, the report is on the page from the next daily build.

An approved MEL report shows only when the film is on the list already. If no scan or report shows FEL, it
also takes the film out of the Radarr file.

## Use it with Radarr

`https://chodeus.github.io/fel-disc-list/radarr.json` holds every film on the list, without the TV shows
and the films on the Reddit list where every scan and report so far shows MEL.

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
