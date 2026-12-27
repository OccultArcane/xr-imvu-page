# XR — the shop page and the tools beside it

One page, served from the repository root: `index.html` with `styles.css` and the
pictures in this folder. It is built for the IMVU shop frame, which is about
1180 × 600, so the whole page is designed to sit in one screen at that size and
still stack on a phone. There is no build step and no server-side code.

## The page

The page has five parts, top to bottom:

- **The bar** — the creator's status dot and word, the clock and date, and the
  three channel links. The bar is the same at every width.
- **The creator rail** — the button "Shop these creators" down the left, with the
  five creator cards. Hovering or focusing the words opens the cards onto an
  arch; the cards grow, the panel gives up the room, and the whole thing fits in
  the frame. Below 760px the arch is off and the cards stay stacked.
- **The drop panel** — "weekly / DROP" on the left, the countdown ticket on the
  right with the notice line, the days, hours, minutes and seconds, and the
  Friday time. The countdown is computed from the visitor's own clock, so the
  page needs no server to be right.
- **The releases** — the semi-live feed of eight product cards. The row scrolls
  sideways; each card shows the picture, the name and the price.
- **The footer** — the line about theft and the two closing marks.

A hidden block under the releases holds a product's derivable files: it reads
`assets/derivable-assets/<product>.txt`, one picture path per line, and stays
hidden when the open product has no such file.

### What the page loads

| File | What it is |
| --- | --- |
| `index.html` | The page: markup, styles link and one script block at the end |
| `styles.css` | All of the styling, including the 600px frame rules |
| `assets/background.jpg` | The ground: the dark image with the marks and contours |
| `assets/logo.png` | The wordmark in the bar |
| `assets/favicon.png` | The tab icon |
| `assets/products/*.webp` | The eight release pictures, one per card |
| `assets/status.json` | The creator's last label, used when the endpoint is away |
| `assets/derivable-assets/*.txt` | One product's derivable picture paths, when it has them |

The fonts come from Google Fonts: Bodoni Moda for the italic serif words and Mona
Sans for everything else.

### The marker bands

A marker is a white band with the page showing through its letters. The band is
the same SVG plate the "NEXT DROP" tab uses: a mask cuts the live words out of
it, so the background, the mark and the contours fill the letters rather than a
second ink lying on the band. The band keeps its ragged edge and sweeps in from
its own edge.

The five creator names keep their ink instead. Their chip is a black band over a
portrait, and a hole there would show whichever picture is behind it — a dark
portrait would swallow the name.

### The creator status

The dot in the bar asks the status endpoint first:

    https://site-2802fe79c2704493878ad5de9a76ce50.freebuff.page/

It answers three keys and reads the account on every request, so a published page
shows the account as it is now:

```json
{ "status": "Online", "source": "public", "updated_at": "2026-12-10T21:20:41Z" }
```

If the endpoint cannot be reached, the page falls back to `assets/status.json`,
which is what a preview opened from disk has. The page reads `status`, `manual`
and `updated_at`. A stamp older than three minutes counts as stale: the dot takes
the unknown state and the word reads "Stale", so a reading that stopped looks
stopped instead of looking offline.

`tools/track-status.py` is what keeps `assets/status.json` current on this
machine. A Windows task, **XR status refresh**, runs it as `--watch 30`: one
long-lived process that asks IMVU twice a minute and rewrites the file, and
leaves the last label in place when a read fails. The label is only ever Online or
Offline, because the anonymous record carries nothing finer.

## The tools

Five tools read or write the creator row. The page lists its creators as a deck of
cards: one link per card, the picture in a frame, the name in a marker chip, and
the name again in the link's `aria-label`.

| Tool | What it does |
| --- | --- |
| `tools/creator-lookup.py` | Looks a username up and prints the card: the member id, the shop link, the listings, the picture and a block in the page's own markup |
| `tools/refresh-creators.py` | Points each card at that creator's current picture, one card at a time, and reports which cards moved |
| `tools/probe-imvu.py` | Asks IMVU, from wherever it runs, for everything the refresh needs, and puts the answers through the same parsers. Writes nothing |
| `tools/test_creator_cards.py` | Checks the row as it stands: every card's name, shop link and picture agree, and the chip and the `aria-label` say the same name |
| `tools/test_refresh_creators.py` | Feeds the refresh made-up avatar pages and checks which picture wins: an animation over a still, and an animation never downgraded |

Also in `tools/`:

| File | What it does |
| --- | --- |
| `tools/check_all.py` | Runs the suites below and the line-ending check, in one go |
| `tools/test_creator_lookup.py` | Covers the picture rule in `creator-lookup.py` |
| `tools/track-status.py` | Writes `assets/status.json` from IMVU, once or as a watcher |
| `tools/test_track_status.py` | Covers the watcher's rules, and the preview server's refusals |
| `tools/serve.py` | Serves the page for preview with the stylesheet stamped by its own modification time |
| `tools/refresh-products.py` | Asks the shop for the eight newest listings, rebuilds their pictures into `assets/products/` and rewrites `assets/products.json`; the release cards in `index.html` are then laid out from that list |

## Running the checks

    python tools/check_all.py

It checks the line endings of every tracked text file, then runs the four suites
it knows about: creator cards, creator lookup, creator refresh and the status
watcher. It stops at the first failure and prints that suite's output. A suite
whose file is missing is skipped by name, not failed, so the run stays correct
while a tool is away.

## Previewing locally

    python tools/serve.py --supervise   # http://127.0.0.1:4173

The server stamps the stylesheet link with the file's modification time, so an
edit to `styles.css` cannot be served from the browser's cache. A Windows task,
**XR preview server**, keeps it running; a second copy asked for the same port
logs `standing down` and exits rather than fighting over it.

`serve.py` also stamps `assets/products.json` when that file is present. The page
does not read it; the stamp is there for the tools that do.
