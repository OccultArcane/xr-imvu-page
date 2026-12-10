# Assets

| File | What it is | Used by |
| --- | --- | --- |
| `background.jpg` | The gothic plate (2048×2048) | Full-page background layer behind every section |
| `logo.png` | The chrome XR mark, 900×617 | Pinned hero mark |
| `favicon.png` | 256×256 crop of the logo | Browser tab |
| `social/instagram.svg` | Instagram brand mark | Top bar |
| `social/pinterest.svg` | Pinterest brand mark | Top bar |
| `social/discord.svg` | Discord brand mark | Top bar (dimmed — no invite yet) |
| `creators.json` | Creator id → live IMVU picture | Reference for the avatar URLs |
| `products.json` | The IMVU shop's eight newest items, newest first | Rendered into the releases row at load |
| `status.json` | The creator's presence label | Top bar — the status dot and its word |
| `notification.txt` | The line the notice strip types out | Notice strip under the top bar |

`logo.png` is processed: the dead black border was cropped and the black background keyed
to transparency, so it drops onto the plate with no visible rectangle and no blend mode.
In the hero it is sized to the plate's own circle and centred on it, so the ink sits just
inside the arc.

## Creator status

`tools/track-status.py` keeps it current: it reads IMVU's public user record for the XR
member (`api.imvu.com/user/user-106440837`), checks the username really is `xr`, and
writes `Online` or `Offline`, so the dot reflects the account rather than someone's
memory. A Windows scheduled task, **XR status refresh**, runs it as `--watch 30`: one
long-lived process that asks IMVU twice a minute. Windows Task Scheduler cannot trigger
more than once a minute, so the task's own repeat is only the restart net — while the
watcher runs, Windows counts the task as running and starts nothing. Changes are logged to
`%TEMP%\xr-status.log`, and a failed read leaves the last known label in place. Every poll
is also written to `%TEMP%\xr-availability.log` — one line per look with the `source`
(`public` or `override`), the `online` flag, the label it produced and the confirm streak
— rotating at 256 KB into `.1`. It records the uninteresting samples as well as the
changes, so a reading that quietly stops moving is visible there. The page re-reads
`status.json` every 30 seconds, so the dot changes without a reload and lags the account
by at most about a minute.

**The label is only ever Online or Offline.** IMVU's client modes — "Creating", "Do Not
Disturb" — are published only to a signed-in visitor, by the avatar card at
`avatars.imvu.com/api/avatarcard.php`; the anonymous record leaves `availability` empty
whatever mode the client is in, and reading the card would cost a session cookie plus a
second request on every poll. No session has ever been available here, so the watcher does
not pretend to read them: the card and session code that used to try was removed rather
than left dormant, along with its capture tools and tests.

`status.json` is three keys:

```json
{
  "status": "Online",
  "source": "public",
  "updated_at": "2026-11-15T15:35:19Z"
}
```

`source` is `public` for a reading from IMVU, `override` for a hand-set label. The page
reads `status`, `manual` and `updated_at` and ignores anything else.

`updated_at` is rewritten on **every** poll, whether or not the label moved, and it is the
one key excluded from the change comparison. Without it a watcher that died at nine and
one that has said "Offline" all day produce identical files. The page treats a stamp older
than three minutes as **stale**: the dot takes the unknown state, the word reads `stale`,
and the tooltip says when the last reading was — so a dead task looks dead instead of
looking offline. That dot is the same open ring as every other state, in its dimmest grey
(`#3a3a43` against offline's `#4d4d57`). At 6px those two greys are 1.35:1 apart, which is
no distinction at all: the word and the tooltip are what separate "nobody has read this"
from "the creator is away". If that ever needs to be legible from the dot alone, withhold
its halo (as the hand-set ring does) so an unlit ring means no reading.

That diagnostic is only available where the watcher could be running. The plate shows
always on loopback or from `file://` (`CAN_READ_LIVE`); anywhere else — GitHub Pages
included — it is hidden from the moment the script loads and never shown, whatever
`status.json` happens to say.

## Live status on the published site

`worker/` holds that endpoint: a Cloudflare Worker deployed through Sites as **XR status
endpoint** (`https://site-2802fe79c2704493878ad5de9a76ce50.freebuff.page/`), redeployed
from `worker/deploy.json`. It reads the same public record `tools/track-status.py` reads,
checks the username is `xr`, and answers `{status, source, updated_at}` with
`Access-Control-Allow-Origin: *` and `no-store`. A failed read answers 502 with an error
rather than "Offline" — answering offline for an account nobody could check is the one
wrong answer it must not give.

Raw readings are not safe to publish. Measured over a minute, IMVU's flag flipped
True/False on nearly every 30s sample while the client was open, so a raw endpoint would
make the plate strobe between creating and offline every poll. The Worker therefore
applies the watcher's own rules to one row in its D1 database: **two agreeing samples
before claiming Online**, and **six minutes of offline before believing it**. Every
visitor gets that settled label; the response carries `x-xr-state: settled`, or `degraded`
(with the raw label) if the database is unreachable.

The first request into an empty database seeds the label from that single reading, so the
very first visitor after a cold start can see the raw state for a poll or two before the
confirm/grace rules take over.

The rule itself is `settle()` in `worker/index.js`, and `worker/settle.test.mjs` covers it
without IMVU, a database or a deployment: `node --test worker/` (9 tests). They pin the
two-sample confirm, both edges of the six-minute window, a true sample cancelling the
countdown and starting a fresh one, the measured flapping case (forty alternating samples
never drop the label), that a settled state stops writing, and that `settle` does not
mutate its input.

`worker/http.test.mjs` covers the handler around it, with `fetch` stubbed and `env.DB`
faked, so 26 tests run without IMVU or a deployment: the 502 for an unreachable IMVU, an
HTTP error, a payload with no presence flag and a payload for the wrong account; the
`degraded` fallback when D1 cannot read or write, and when there is no binding at all;
CORS and `no-store` on every answer including the 502s; the 204 preflight costing no
upstream read; 405 on a write method; HEAD with no body; and that the upstream read is
sent with `cf.cacheTtl: 0`. Both files were checked against deliberately broken rules — a
200 instead of 502, a dropped `cache-control`, `degraded` relabelled `settled`, a dropped
CORS origin, an unchecked upstream status, a relaxed confirm, a shortened grace, an
ignored grace and an upsert with its arguments swapped — and each break failed tests. The
fake accepts any statement, so those tests prove the handler, not the SQL. `python
tools/check_worker_d1.py` is what proves the statements: it starts the Worker under
`wrangler dev` against a throwaway local D1 (`worker/wrangler.test.jsonc`), drives it with
requests and reads the database behind it, then stops the server and deletes the state.
Eleven checks: the table is created with the key `ON CONFLICT` needs, a cold start inserts
one row, a change updates the existing row through the upsert, a change against a deleted
row inserts one, a dropped table is recreated rather than degrading, five concurrent
requests leave one row, and GET/OPTIONS/POST/HEAD carry the expected headers and statuses.
`--keep` leaves the database and `wrangler.log` behind for inspection. It exits non-zero
if any check fails, and the assertions do not depend on whether the account is online —
they look at what the upsert did to the row, not at which label the current reading
produced. `worker/schema.test.mjs` pins the schema check on its own: each test imports
`index.js` under a fresh query string, so the module's `schemaReady` flag cannot make the
answer depend on which test ran first. The first request creates the table and later ones
do not, a new instance checks again rather than assuming, and a failed create leaves the
check unspent so the next request retries. It also covers a table that vanishes under a
warm isolate: the failure resets the cached check and the request is retried once, so the
table is made again instead of every later answer reporting `degraded`; if the database
stays broken it degrades after that one retry rather than looping. `worker/package.json`
exists only to tell Node the sources are ES modules.

The page asks that endpoint first and falls back to `assets/status.json`, so a published
page shows the account as it is now, while a preview opened from disk — or a visit made
while the endpoint is unreachable — still gets the label the watcher wrote here.

Two files implement that one rule — `tools/track-status.py` decides what
`assets/status.json` says locally, the Worker decides what the published page is served —
so `tools/test_settle_parity.py` drives both over the same sample sequences and requires
the same answer at every step (6 tests over 7 scenarios, `node` required). It compares the
state as well as the word — the online streak and when the offline window opened — because
two implementations can print the same label from counters that have drifted, and a few of
those values are pinned outright in case both sides move together. The expectations are
frozen, so a change to either implementation fails the test at the scenario and step that
moved.

They share one structure, which is the Worker's: an online sample that is not yet
confirmed leaves the published label alone, and the six-minute window starts at the first
offline sample rather than at the last one seen online. The watcher used to do neither —
it could print Offline on a true reading and Online on a false one around a gap, and it
gave up one poll (30s) early. Both were fixed in `settle_label()`, which now keeps
`offline_since` in its state instead of `last_online`; an old `state.json` with only
`last_online` simply opens a fresh window on the next offline sample. With nothing
published yet either side takes the reading as the label, so a first-ever poll does not
wait for a second sample.

To make the plate work on a static host, point the page at a live endpoint. `index.html`
carries `<meta name="status-source" content="" />`; leaving it empty means
`assets/status.json`, and filling it with a URL that answers the same three keys
(`status`, `source`, `updated_at`) makes the plate available there too. On such a build
the plate appears while the reading is fresh and hides again if the endpoint stops
refreshing it, so a dead endpoint cannot leave it claiming a reading. Nothing else in the
page changes; `tools/track-status.py` still writes the local file. Showing it there just
for the few minutes a freshly committed stamp looks fresh was worse than hiding it: a
visitor would watch the plate claim a reading and then disappear. A static host serves
`status.json` as a frozen file, so its stamp is always minutes or hours old, and a plate
that could only ever say `stale` is worse than no plate at all: it is a broken-looking
widget rather than a live one. Hiding it is the honest answer to a host that cannot know.
A throttle pause still refreshes the stamp, because the watcher is alive and deliberately
holding the last label, and so does a hand-pinned `manual` label; only a poll that never
finishes leaves it behind.

The published flag is a heartbeat, not a session: measured against the real account it
flipped to offline for minutes at a time while the client was open, which made the dot
flash online/offline every few minutes. So the watcher only claims online after two
agreeing samples (`ONLINE_CONFIRM`), and only accepts offline once it has outlasted a
six-minute grace window (`ONLINE_GRACE`). A genuine log-off therefore darkens the dot up
to six minutes late, which is the price of it not flickering.

When IMVU answers 429, or a body saying "too many requests", the watcher stops asking for
two minutes (`THROTTLE_SECONDS`) and logs `throttled: IMVU answered 429 … — last label
kept` once, leaving the label untouched on every poll in between rather than retrying a
rate limit every 30 seconds until it becomes a block. The page itself no longer paints a
default reading while `status.json` is being read — that was the flash of a confident dot
and then grey on every load.

The page has one rule: a label beginning `off` shows **offline** — the same open circle as
creating, unlit: a 1px grey ring with the middle left dark and a grey halo instead of the
red, holding still. The grey itself is the one the footer's "The Art of Immersion" line
wears. Everything else shows **creating**: this is a creator's page, so being at the desk
is the creating state, and the plate wears a **red ring with a transparent centre** under
the 1.4s flash. The plate and the `new` markers both draw `--red-ring`, so every red dot
on the page is one identical open circle: a 1px ring, a dark middle, the same halo. Their
blinking is kept in step too — CSS animations start whenever their element did, and the
plate only starts once the status says creating, so the page restarts them together after
each status read rather than letting the plate drift against the markers. `status.json`
still records the reading as `Online`, because that is what IMVU published; only the plate
renames it. The test is one prefix check on the lowercased label, because the watcher
writes nothing else — `Offline` or `Online`, never a client mode — so there is no other
label to map and no online state in between to fall through to.

Without a session a mode can only be set locally, with `assets/status.override.txt`:

    printf 'Creating\n' > assets/status.override.txt   # shows creating until cleared
    rm assets/status.override.txt                      # back to IMVU's answer

Any label on its first line outranks IMVU while the file is there (the log records it as
`(override file)`). A hand-written `"manual": true` in `status.json` is honoured too, and
while that flag is set the dot renders **hollow** — a ring instead of a filled dot, with
its glow withheld — so a pinned reading never passes for a live one. The override file
alone does not set that flag, so its label wears the normal filled dot.

`python tools/test_track_status.py` covers all of it: stdlib only, no network, every path
redirected to a temp directory, with the presence read stubbed — the confirm streak, the
grace window, a failed read keeping the last label, the stamp moving on every poll and
during a pause, the override and manual labels, and a change being logged once. One class
takes the stubs away: `RealRateLimit` starts a throwaway server on `127.0.0.1` and answers
a real `429`, and a `200` whose body says "too many requests", so the code that reads the
status line is exercised over a socket. `ServeDenyList` checks that the preview server
refuses cookie files in every encoding.

The watcher runs that suite once before it starts watching and **refuses to start** if it
fails: exit code 2, and one log line naming the failing tests (`self-check failed: 3
failing (…) — not starting`). A broken edit therefore cannot go live in the scheduled task
— the task simply does not run, `status.json` keeps its last label, and the log says why.
A one-off run warns but still runs, since that is how the edit gets debugged;
`--skip-self-check` silences the warning. The check is a subprocess rather than an import,
so it exercises the file on disk exactly as the task would.

## Being told when it changes

The watcher already knows the moment the label moves — it is the thing that writes it. Add
a webhook URL to `assets/notify.url` (one line, gitignored) and it posts "XR is now Online
(was Offline)" there, once per change, and nothing while the label holds.

The deployment has no scheduler of its own: Sites serves the endpoint on request, so
nothing in the published Worker can start a message. The watcher is the only process that
runs on its own, which is also why the notifications stop when the machine is off (and why
the plate says `stale` rather than guessing).

**Discord** (simplest if the server already exists): Server Settings → Integrations →
Webhooks → New Webhook → Copy Webhook URL, then:

    echo "https://discord.com/api/webhooks/…" > assets/notify.url

A URL containing `discord.com/api/webhooks` gets a JSON body (`{"content": …}`); anything
else gets the message as plain text, so `https://ntfy.sh/<your-topic>` works from the ntfy
app with no account and no JSON.

**To make it live**, restart the scheduled task — the watcher runs continuously and does
not reload its own file:

    schtasks /End /TN "XR status refresh"
    schtasks /Run /TN "XR status refresh"

`XR_NOTIFY_URL` overrides the file if you would rather keep it in the environment. A
webhook that fails is logged (`notify failed: …`) and otherwise ignored: the page still
gets its label, because a notification is not worth a stale plate. Override and manual
labels notify too — they go through the same write.

## Checking everything

    python tools/check_all.py

Runs every check in one go, cheapest first, and stops at the first failure with that
suite's exit status:

- `node --test worker/` — the settle rule, the HTTP layer and the schema check, with
  `fetch` stubbed and `env.DB` faked
- `python tools/test_track_status.py` — the watcher, over loopback sockets, including the
  notification webhook
- `python tools/test_update_descriptions.py` — the caption rewriter, against a loopback
  editor
- `python tools/test_settle_parity.py` — the watcher's rule against the Worker's, sample
  by sample
- `python tools/check_worker_d1.py` — the Worker under `wrangler dev` against a real local
  D1

A passing suite prints one line; a failing one prints its output. Expect about 100
seconds, most of it the D1 harness waiting for wrangler to start. `node` has to be
installed; the harness downloads wrangler on first use.

## Page order

Pinned mark → top bar (clock, status, channels) → notice strip → launch panel (creator
chips, drop head, countdown, releases grid) → footer.

## Ported from `xr-launch-countdown`

- **Countdown** — the weekly drop, every Friday at local midnight. The target is derived
  from the clock (`nextDrop()` in `index.html`), so it rolls over to the next Friday the
  moment a drop opens; the label switches to "Drop day" on the day itself. Change
  `DROP_WEEKDAY` (5 = Friday, 0 = Sunday) or `DROP_HOUR` to move it.
- **Product tiles** — rendered from `products.json` at load: name, price in credits and
  the link into the shop, with the rebuilt WebP in `assets/products/`. Six cards show on
  the desktop row and two on a phone; past that the row clones itself and loops.
- **Creators** — `chokinglotus`, `G59`, `Numen`, `scissors` and `ibriprofen`, in that
  order, each linking to their IMVU shop by manufacturer id: `272737258`, `119374898`,
  `179356122`, `345204947` and `114942714`. The shipped JPEG paints immediately; their
  current IMVU upload replaces it once it decodes, so the frame never blanks. That live
  picture is IMVU's own `catalog/image_avatar.php?cid=<shop id>`, so each card's picture
  URL carries the same id as its shop link — `tools/test_creator_cards.py` fails the build
  when those disagree. Add another with `python tools/creator-lookup.py <username>
  --insert`, which reads the id from their own avatar page rather than trusting a number
  typed by hand.
- **Socials** — Pinterest and Instagram point at the real accounts. Discord has no invite
  in the source project either, so it renders dimmed and unclickable.
- **Clock** — `[ HH:MM:SS ]` in the bracket style, from the local system clock.

To change the products by hand, edit `assets/products.json` — newest first. Each entry
needs `id`, `name`, `price`, `src` (a file in `assets/products/`) and `url`; the row
renders whatever the list holds and the count in the heading follows it. `image` keeps the
original CDN URL for reference.

## Product captions

The caption sits below the artwork, not on it. A card is `a.tile` holding a
`span.tile__frame` — the picture area, which carries the border, the radius and the 5:4
`aspect-ratio` — followed by a `span.tile__info` with the name and the credits. The image
fills the frame and the frame takes the card's height, so the picture gets all of it and
nothing from the caption overlaps it. There is no scrim, and the caption no longer fades
on hover: it is outside the picture, so there is nothing to clear away from.

Every caption reserves two lines for the name — `min-height: 2.6em`, two lines at the
`1.3` line-height — and clamps anything longer with `-webkit-line-clamp: 2`, so a name
past two lines is cut with an ellipsis instead of growing the caption. The reservation is
what keeps the row even: the cards are one flex row, so a name wrapping to a third line
would make its own card taller and drop its price below its neighbours' prices, and the
seam between one caption height and the next is immediately visible. The cost is one blank
line above the price on a card whose name fits on a single line.

The frame is 5:4 for the same reason IMVU's own listings are: it publishes product images
at 100x80. At that ratio `object-fit: cover` has nothing to crop, so the six-across row
(about 138px at a 992px window) draws each image at close to its own size instead of
stretching it.

An earlier layout put the caption over the artwork behind a gradient scrim, and the
contrast measurements taken against it — worst case 7.83:1 on a wrapped first line at
640px — belonged to that layout only. They are not carried over: the ink now sits on the
page's dark plate, not on the picture. If the caption ever moves back over the artwork,
that gradient (0.55 at 12%, 0.80 at 40%, 0.94 at 100%) and those measurements are where to
start, and the first line of a wrapped name is the line to re-measure.

## Adding a creator

`tools/creator-lookup.py` reads a username's IMVU pages for you and prints a card ready to
paste into `.creator-list`:

    python tools/creator-lookup.py scissors

It prints the member id, the shop link, how many listings that shop holds, the picture URL
and the `<li>` block. `--insert` skips the copy-and-paste: it drops the card at the end of
`.creator-list` in `index.html` (or the file given with `--index`), writing through a
temporary file and keeping the page's own line endings. Re-running it for a creator
already in the row reports that and leaves the page untouched.

The card's `src` is the profile's own picture, taken from its `avBigPic` block because the
same page also lists other members' thumbnails — an animated avatar comes back as a `.gif`
and keeps moving, so a new card animates without anything else being done. Nothing is
downloaded: there is no copy of the portrait shipped beside the page, so there is no old
picture left for a newer one to be swapped over. If the profile hands back a picture that
carries no member id (a Snap photo doesn't), the card uses `image_avatar.php?cid=<id>`
instead, which is static but addressed by the id. If the shop that answers to that id
belongs to a different name, the member has no storefront and the script links their
profile instead.

## Previewing locally

    python tools/serve.py --supervise   # http://127.0.0.1:4173, restarts itself if it exits

The preview is also registered as a Windows scheduled task, **XR preview server**, which
runs that command every minute. It never exits while healthy, so Windows treats it as
already running and starts nothing extra; if it ever dies, the next minute's trigger
brings it back, and the watchdog inside it covers a crash of the server child within about
a second. A second copy asked to serve the same port logs `standing down` and exits rather
than fighting over it.

`sw.js` no longer serves anything. The page it used to fall back to, `offline.html`, is
gone: the page at the root reads its own pictures and status, so an offline copy of a
storefront that no longer exists would only be a stale page under a live address. What is
left in `sw.js` removes the old worker from browsers that still hold it — it drops the
`xr-` caches and unregisters itself — because a browser keeps running the worker whose
script it can no longer fetch. No page registers a service worker now. Once no browser can
still hold the old registration, `sw.js` can be deleted too.

Stop or remove it with:

    schtasks /end /tn "XR preview server"
    schtasks /delete /tn "XR preview server" /f

Use this rather than `python -m http.server`. It stamps the page it serves with the
modification time of the files behind it: the stylesheet link becomes
`styles.css?v=<mtime>`, and a `<meta name="products-version">` tag carries
`assets/products.json`'s, which the page appends to its own request. So a CSS edit always
produces a new URL and the browser cannot show an old sheet — which is exactly how the
releases label once appeared left-aligned when the CSS already said otherwise — while the
hourly products refresh revalidates one stable URL instead of being re-downloaded every
minute. The page is sent `no-store` and assets `no-cache`, so nothing goes stale. Request
lines go to `%TEMP%\xr-serve.log`, which rotates at 256 KB into a single `xr-serve.log.1`
backup, so the file cannot grow without bound. `index.html` itself keeps a plain
`styles.css` link and an empty meta tag, so it still works opened straight from disk or on
any static host, where the page falls back to a timestamp.

## Keeping the releases current

IMVU's shopfront is server-rendered and sends no CORS headers, so the page cannot read it
directly. `tools/refresh-products.py` reads it instead — it pulls the newest listings for
the XR shop (manufacturer `106440837`), rebuilds each thumbnail as a 300×240 WebP and
rewrites `products.json` atomically. A Windows scheduled task, **XR product refresh**,
runs it hourly, so a new listing is in `products.json` within the hour. That file reaches
the published page only when it is pushed — Pages serves the repo, and nothing here
commits — and the page re-reads `products.json` every 60s, so it appears within a minute
of that push. Each run appends one line to `%TEMP%\xr-products.log`.

The task itself runs `tools/refresh-hourly.py`, not this script directly: the page also
depends on the creator pictures, whose URLs carry a token that only goes stale silently,
so one action runs both refreshes in order and neither can take the other down with it.

The shop only publishes 100×80 originals — checked against the listing markup, the product
page's `resized_image` service (which caps at the source), the API's `product_image` field
and the obvious filename variants, all of which return the same 100×80 PNG — so each
300×240 thumbnail is a 3× enlargement, and no resampling can invent detail that was never
captured. What can be recovered is edge contrast, and it is applied **before** the resize:
sharpening the 100×80 original hands LANCZOS stronger gradients to interpolate, which
measured 276 against 190 (variance of the Laplacian, both scaled to the 229px the card
actually draws) for a single post-pass, with only faint ringing where a heavy post-pass
leaves halos. A light `1.2/80` pass afterwards settles the result. Anything stronger
looked crisper in a metric but showed visible halos around the bright silver in the septum
pieces, so `PRE_SHARPEN`/`POST_SHARPEN` are deliberately conservative. Thumbnails carry
`imageStyle`; bump `THUMB_STYLE` when the pipeline changes so old files rebuild even
though their source bytes never moved.

Thumbnails are only rebuilt when the picture behind them actually changes. Each entry
records a `imageHash` of the source image (plus `imageEtag`/`imageModified` when the CDN
offers them), so a refresh sends a conditional request, gets `304 Not Modified`, and
leaves both the file and its timestamp alone — eight files are no longer re-encoded every
hour for nothing. A source that does change, a missing thumbnail, or a record with no hash
all still force a rebuild, and the run reports `(N images rebuilt)` so a quiet run is
visible as such.

    python tools/refresh-products.py
    python tools/refresh-products.py --count 12

Run it on a schedule and the row stays current: the page re-reads `products.json` every
minute while it is open and only re-renders when the list actually changed. On Windows,
the hourly task (this is the one registered here, named **XR product refresh**, starting
at :07):

    schtasks /create /f /tn "XR product refresh" /sc hourly /mo 1 /st 00:07 ^
      /tr "\"C:\path\to\pythonw.exe\" \"%CD%\tools\refresh-hourly.py\""

`tools/refresh-hourly.py` is the whole of the task's work: it runs `refresh-products.py`
and then `refresh-creators.py`, one after the other, and appends one line per tool to
`%TEMP%\xr-hourly.log` — `products: ok in 2.3s -- wrote assets\products.json with 8
products`, `creators: ok in 5.7s -- every creator card is already current (5 cards)`, or
`creators: failed in 0.4s (exit 1) -- <its last complaint>`. A failing tool is logged and
the other still runs; the wrapper exits 1 if either failed, so the task's own **Last
Result** shows it. Each tool is a subprocess with a five-minute cap, so a hung request
cannot wedge the next hour's run.

To point an existing task at it, do **not** use `schtasks /change`: it re-authenticates
the run-as account and stops at `Please enter the run as password for matt:`, which never
returns and leaves the task untouched. The task's logon type is `InteractiveToken`, so
re-registering its own XML needs no password:

    schtasks /query /tn "XR product refresh" /xml > task.xml
    :: change <Arguments> to ...\tools\refresh-hourly.py, then:
    schtasks /create /f /tn "XR product refresh" /xml task.xml

On a host rather than a desktop, the same command is the whole cron/Actions step — it
needs Python 3 and Pillow.

## Keeping the creator pictures current

The animated avatars IMVU serves cannot be addressed by id alone: their filenames carry a
token (`avatars/119374898_20348436876a9f21e11da5a.gif`) that only the creator's own avatar
page shows. `catalog/image_avatar.php?cid=<id>` *is* addressable by id, but it always
answers with a static 80x110 JPEG. So each card's id is resolved back to a picture by a
small tool:

    python tools/refresh-creators.py           # rewrite the cards that moved
    python tools/refresh-creators.py --check    # report only

It reads every card's shop id, fetches that creator's avatar page, and picks the file
whose name starts with the id — animated `.gif` first — rewriting that card's `src` in
place. A card that already points at a working animation is kept as it is when the profile
shows nothing readable (private profiles, and accounts that upload a Snap photo, have no
id-carrying file), because falling back to the id endpoint would swap a working animation
for a still. Only when neither exists does the static JPEG take over. It runs unattended
already: the hourly task calls `tools/refresh-hourly.py`, which runs this straight after
the product refresh, so a creator's new avatar is in the page within the hour without
anyone remembering to run it; publishing it is the same commit and push as any other
change. `tools/test_refresh_creators.py` covers the picking rules offline, against fake
pages, and `tools/test_refresh_hourly.py` covers the wrapper around both.

## Rewriting product descriptions

IMVU publishes no API for descriptions, so `tools/update-product-descriptions.py` drives
the creator editor at `https://www.imvu.com/creator/edit_product_html/<id>` — the page you
would use by hand. It reads that page's form, keeps every field exactly as found (the CSRF
token included), replaces only the description textarea and posts the form back, which is
the same thing the Save button does. Both urlencoded and multipart forms are handled,
because the editor may carry an image field; file and button inputs are never re-sent.

The editor needs a signed-in session, and does not say so politely: without a cookie it
answers **200 with the public IMVU homepage**, no form and no redirect. That is why the
script treats "no form on the page" as "not signed in" and stops, rather than reporting a
product as done. It checks one product before touching the rest, and exits 2.

The cookie comes from a file — `%LOCALAPPDATA%\XR\session.cookies` by default — holding
either a raw `name=value; name=value` string or a whole `Cookie:` header copied from a
signed-in browser request. The script never prints it, logs it or writes it into a report,
and `.gitignore` covers any stray `*.cookies`.

    python tools/update-product-descriptions.py --copy-from 76546193
    python tools/update-product-descriptions.py --copy-from 76546193 --apply
    python tools/update-product-descriptions.py --description-file new.html --apply
    python tools/update-product-descriptions.py --ids 76546193 76508289 --apply

Without `--apply` it posts nothing; it prints the old and new text per product and stops.
With it, each run first copies the description it is about to replace into
`%TEMP%\xr-description-backups\<id>.html`, so a bulk edit that goes wrong can be undone by
pointing `--description-file` at the backup. `--ids` defaults to every id in
`assets/products.json`; `--copy-from` uses one product's current description as the text
to write everywhere, so the shop can be brought to a single description without a file.

After each save the script re-reads the page and compares the textarea: a save that did
not stick is reported as `NOT saved` and counted as a failure (exit 3), not as success.

`tools/test_update_descriptions.py` covers this against a loopback fake editor — that the
form and CSRF token are found, that nothing is posted in a dry run, that a page with no
form is read as a missing session, and that multipart forms post too. Python 3 only, no
Pillow.

## Embedding the page in every product

    python tools/embed-page-in-products.py                 # dry run over every product
    python tools/embed-page-in-products.py --apply
    python tools/embed-page-in-products.py --height 900 --apply
    python tools/embed-page-in-products.py --ids 76499972 --apply
    python tools/embed-page-in-products.py --text '<b>Made to order.</b> {{embed}}' --apply
    python tools/embed-page-in-products.py --text-file copy.html --apply
    python tools/embed-page-in-products.py --catalogue assets/catalogue.json --replace --apply
    python tools/embed-page-in-products.py --preview size-check.html --height 700

Puts the published page inside each product's description as an iframe, so a shop listing
carries the site itself rather than a picture of it. It is the description rewriter's
machinery with a different body: same editor, same CSRF handling, same cookie file, same
backups (`%TEMP%\xr-description-backups\<id>.html`), same read-back confirmation and the
same exit codes.

The copy is yours to supply: `--text` takes it on the command line, `--text-file` reads it
from a file (handy for HTML with newlines). `{{embed}}` in that copy is where the frame
goes; without a placeholder the copy is written first and the frame follows it, so both
arrangements work. Without either flag the product keeps the text it had and only gains
the frame.

`--replace` is the other arrangement: the description becomes the frame and nothing else,
dropping whatever the product used to say. It prints how many characters it drops, and the
backup is still written first, so nothing is lost that cannot be put back. Without the
flag the old text is kept above the frame.

The whole region is wrapped in `<!-- xr-embed:start -->` … `<!-- xr-embed:end -->`, so the
script is safe to run repeatedly — the region is replaced where it stands, which means a
re-run with new copy swaps the old copy out rather than leaving both, while any text
outside the markers is untouched. `--url` changes what is embedded, `--height` the frame's
height (640px by default), and the frame always carries a plain link under it.

Whether IMVU keeps an iframe is not something the script can promise: the editor may
sanitise markup on save. That is why every product is re-read and compared after the post
— a stripped frame is reported as `NOT saved` and counted as a failure (exit 3), not as a
success. If that happens across the board, the link under the frame is what visitors still
get, and the backups are how the pass is undone.

`tools/test_update_descriptions.py` covers it too: that every product gets exactly one
frame, that a second run replaces rather than stacks, that a dry run posts nothing, that
`--height` reaches the markup, that `{{embed}}` places the frame inside your copy, that
copy without a placeholder puts the frame after it, that new copy replaces the old copy,
and that a lost session stops the run before anything is written.

## Listing every product

    python tools/list-products.py                  # every page of the shop
    python tools/list-products.py --max-pages 5     # stop early

`tools/refresh-products.py` reads the shopfront only far enough to fill the releases row —
eight pages at most, newest handful into `products.json`. This walks the same pages to the
end and writes everything, which is what a bulk pass over every product needs. The
shopfront is public, server-rendered HTML, so no session and no browser are involved; it
is the same fetch the hourly refresh already does.

It stops at the first page that comes back empty, drops a listing that appears twice, and
stops early if a page adds nothing new rather than paging the same shop forever. Output is
`assets/catalogue.json`: `id`, `name`, `price`, `url`, `image`, newest first as the shop
orders them, plus every id on stdout. At the time of writing that is **305 products over
13 pages**. The file is gitignored — a snapshot for a bulk pass, not something the page
serves.

    python tools/list-products.py
    python tools/embed-page-in-products.py --catalogue assets/catalogue.json --apply

`--preview` writes the frame to a page of its own at whatever `--height` you give it, so
the sizing can be judged in a browser against the product panel without saving anything to
any product, and without a session.
