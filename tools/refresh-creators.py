#!/usr/bin/env python3
"""Keep every creator card's picture pointing at that creator's current one.

    python tools/refresh-creators.py            # rewrite the cards that moved
    python tools/refresh-creators.py --check     # report, change nothing

Each card shows IMVU's own picture, addressed by the id that also drives its shop
link -- no copy is shipped, so nothing stale sits in the page. The catch is that
the pictures are not addressable by id alone: they live on the creator's own
avatar page, as the portrait it shows (`avatars/<id>_<token>.gif` for an
animation, a `Snap_...` photo for anything uploaded) or, failing that, as a file
in its thumbnail strip. A profile that renders no portrait block at all still
has a record (`api.imvu.com/user/user-<id>`) whose `thumbnail_url` names the
picture it shows now, animation included.
`catalog/image_avatar.php?cid=<id>` is addressable by id but always answers with
a static 80x110 JPEG, so it is the last resort rather than the source. This
resolves each id back to a picture and rewrites `src` only where it has actually
moved.
"""

import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "index.html")

AVATAR_PAGE = "https://avatars.imvu.com/{name}"
AVATAR_IMAGE = "https://www.imvu.com/catalog/image_avatar.php?cid={mid}"
# the member record IMVU serves without a login: it names the picture the account
# shows now, whether that is an uploaded photo or an animation
USER_URL = "https://api.imvu.com/user/user-{mid}"

# `thumbnail_url` comes back through IMVU's resizer, which percent-encodes the
# whole path behind this prefix. The picture itself lives where that path points,
# so it is decoded and addressed directly when it is a `catalog/` file (where the
# host is known); anything else -- a Snap photo's userdata path -- keeps the
# resizer's own URL, which serves the identical bytes.
RESIZED = "https://webasset-akm.imvu.com/resized_image/duserimages/"
PICTURE_HOST = "https://userimages-akm.imvu.com/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/141.0 Safari/537.36"
    ),
    "Referer": "https://www.imvu.com/",
}

# the creator row is the deck of cards down the left of the page; CARD keeps the
# whole link, because the rewrite works on that block and swaps only its `src`
LIST = re.compile(r'<div class="deck"[^>]*>(.*?)</div>', re.S)
CARD = re.compile(r'(<a class="deck__item"[^>]*>.*?</a>)', re.S)
# the name sits in the marker, inside the ink span that cuts it out of the band
NAME = re.compile(r'<span class="marker">(?:<span class="marker__ink">)?([^<]*)')
SHOP = re.compile(r'manufacturers_id=(\d+)')
SRC = re.compile(r'<img[^>]*?\ssrc="([^"]+)"')

# the picture the profile itself puts on show. It sits in this block, above the
# strip of other members' thumbnails, and it is the creator's current choice
# whatever its shape: an `avatars/<id>_<token>.gif` animation, or a Snap photo
# whose filename carries no id at all
PORTRAIT_BLOCK = re.compile(r'id="avBigPic"(.*?)(?:id="avFriends"|</table>)', re.S)
PORTRAIT_IMG = re.compile(r'<img[^>]+src="(https?://[^"]+)"')

# the rest of the page carries other members' thumbnails too, so a file there is
# only taken when its filename starts with this creator's own id
OWN_FILE = r'https?://[^"\'\s)]*/avatars/%s_([0-9a-f]+)\.(gif|jpg|jpeg|png)'


def fetch(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=40) as response:
        return response.read().decode("utf-8", "replace")


def alive(url):
    """Whether a picture URL still answers, without downloading it."""
    try:
        request = urllib.request.Request(url, headers=HEADERS, method="HEAD")
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status == 200
    except Exception:
        return False


def portrait(page):
    """The picture the profile itself shows, or None when it shows none.

    This is what a visitor sees as the creator's picture, so it is taken at its
    word: a Snap photo is as current as a file named after the member, and both
    arrive as absolute URLs.
    """
    block = PORTRAIT_BLOCK.search(page)
    if not block:
        return None
    image = PORTRAIT_IMG.search(block.group(1))
    return image.group(1) if image else None


def picture_for(mid, page):
    """The creator's own picture on their avatar page: the portrait, then a file.

    The portrait is what the profile shows, so it wins and keeps its animation
    when it is a .gif. Failing that the page's own file of theirs is used, an
    animated one first. None means the page showed neither -- some profiles are
    private and render no portrait block at all.
    """
    shown = portrait(page)
    if shown:
        return shown

    found = re.findall(OWN_FILE % re.escape(mid), page, re.IGNORECASE)
    if not found:
        return None
    animated = next((token for token, extension in found if extension.lower() == "gif"), None)
    token, extension = (animated, "gif") if animated else found[0]
    return (
        "https://userimages-akm.imvu.com/catalog/includes/modules/phpbb2/images/"
        "avatars/%s_%s.%s" % (mid, token, extension.lower())
    )


def api_picture(mid, opener=fetch):
    """The picture IMVU's own record names for this member, or None.

    `thumbnail_url` is IMVU's resized copy of whatever the account shows right
    now -- animation and all -- and it is there even for a profile whose avatar
    page renders no portrait block at all, which no amount of page scraping can
    get past.
    """
    try:
        payload = json.loads(opener(USER_URL.format(mid=mid)))
    except Exception:
        return None

    denormalized = payload.get("denormalized") or {}
    entry = denormalized.get(payload.get("id"))
    if entry is None and denormalized:
        entry = next(iter(denormalized.values()))
    data = (entry or {}).get("data") or {}
    shown = (data.get("thumbnail_url") or "").strip()
    return original_file(shown) if shown else None


def original_file(shown):
    """The file a resizer URL points at, when the path says where it lives."""
    if not shown.startswith(RESIZED):
        return shown
    path = urllib.parse.unquote(shown[len(RESIZED):])
    path = path.split("/tpreserve/", 1)[-1]
    if path.startswith("i/"):
        path = path[2:]
    if path.startswith("catalog/"):
        return PICTURE_HOST + path
    return shown


def cards(html):
    """Every card in the row, as the name, shop id, picture and markup it has."""
    row = LIST.search(html)
    if not row:
        return []
    out = []
    for block in CARD.findall(row.group(1)):
        name = NAME.search(block)
        shop = SHOP.search(block)
        src = SRC.search(block)
        if name and shop and src:
            out.append({
                "name": name.group(1).strip(),
                "shop": shop.group(1),
                "src": src.group(1),
                "markup": block,
            })
    return out


def resolve(card, opener=fetch, ping=alive):
    """The URL this card's picture should point at, following its id.

    The picture the profile itself shows wins. Failing that -- a profile that
    renders no portrait block -- the member record names the current picture.
    Then an animation the card already has is kept while it still answers: the id
    endpoint's JPEG is static, so falling back to it would trade a working
    animation for a still picture. Only when none of those exist does it take over.
    """
    try:
        page = opener(AVATAR_PAGE.format(name=urllib.parse.quote(card["name"])))
    except Exception:
        page = ""

    found = picture_for(card["shop"], page)
    if found:
        return found

    # the page rendered nothing to read: the record still says what they show
    named = api_picture(card["shop"], opener)
    if named:
        return named

    if card["src"].lower().endswith(".gif") and ping(card["src"]):
        return card["src"]

    return AVATAR_IMAGE.format(mid=card["shop"])


def refresh(html, opener=fetch, ping=alive):
    """The page with every card's picture current, and the cards that moved."""
    moved = []
    for card in cards(html):
        wanted = resolve(card, opener, ping)
        if wanted == card["src"]:
            continue
        old = SRC.search(card["markup"])
        updated = card["markup"][: old.start(1)] + wanted + card["markup"][old.end(1):]
        html = html.replace(card["markup"], updated)
        moved.append((card["name"], wanted))
    return html, moved


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Point each creator card at their current picture.")
    parser.add_argument("--check", action="store_true", help="report what would change, write nothing")
    args = parser.parse_args()

    with open(INDEX, encoding="utf-8", newline="") as handle:
        html = handle.read()

    updated, moved = refresh(html)

    if not moved:
        print("every creator card is already current (%d cards)" % len(cards(html)))
        return 0

    # one line, because it is the line the hourly wrapper logs: which cards moved
    # and whether each kept an animation or took the still endpoint
    moved_by = ", ".join(
        "%s %s" % (name, "animated" if wanted.lower().endswith(".gif") else "still")
        for name, wanted in moved
    )

    if args.check:
        print("%d card(s) would move (%s); nothing written (--check)" % (len(moved), moved_by))
        return 0

    temporary = INDEX + ".tmp"
    with open(temporary, "w", encoding="utf-8", newline="") as handle:
        handle.write(updated)
    os.replace(temporary, INDEX)

    print("%d card(s) updated in index.html (%s)" % (len(moved), moved_by))
    return 0


if __name__ == "__main__":
    sys.exit(main())
