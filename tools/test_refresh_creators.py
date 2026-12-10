#!/usr/bin/env python3
"""Tests for tools/refresh-creators.py, against fake avatar pages.

The live site is reachable, but a test that depends on what a creator's avatar
looks like today would change the moment they upload a new one. These feed the
same shaped pages instead and pin the two rules that matter: an animated file
beats a still one, and an animation that still works is never downgraded.
"""

import importlib.util
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "tools", "refresh-creators.py")

GIF = "https://userimages-akm.imvu.com/catalog/includes/modules/phpbb2/images/avatars/%s_%s.gif"
JPG = "https://userimages-akm.imvu.com/catalog/includes/modules/phpbb2/images/avatars/%s_%s.jpg"
STILL = "https://www.imvu.com/catalog/image_avatar.php?cid=%s"
# a photo uploaded from the client: no member id anywhere in the filename
SNAP = "https://userimages01-akm.imvu.com/userdata/72/73/72/58/userpics/Snap_%s.jpg"


def portrait_block(src, after=''):
    """The profile's own picture block, the way the avatar page renders it.

    The block is closed by the table the real page wraps it in, so the same
    terminator is here: anything after it is the strip of other members.
    """
    return '<div id="avBigPic"><a href="https://secure.imvu.com/">\n<img alt="avatar picture" src="%s"></a>\n</div></table>%s' % (src, after)


def load():
    spec = importlib.util.spec_from_file_location("refresh_creators", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def entry(name, shop, src):
    """One card as the tool reads it, plus the markup a rewrite works on."""
    return {
        "name": name,
        "shop": shop,
        "src": src,
        "markup": '<img src="%s" alt="" width="52" height="72" loading="lazy" referrerpolicy="no-referrer" />' % src,
    }


def row(*entries):
    """The deck the page shows the cards in, in its own markup."""
    return '    <div class="deck" id="creators-deck">\n%s    </div>\n' % "".join(
        '      <a class="deck__item" href="https://www.imvu.com/shop/web_search.php?manufacturers_id=%s" target="_blank" rel="noopener noreferrer" aria-label="%s">\n'
        '        <span class="deck__frame">\n'
        '          %s\n'
        '        </span>\n'
        '        <span class="deck__name"><span class="marker"><span class="marker__ink">%s</span></span></span>\n'
        '      </a>\n' % (e["shop"], e["name"], e["markup"], e["name"])
        for e in entries
    )


class PickingAPicture(unittest.TestCase):
    def setUp(self):
        self.module = load()

    def test_an_animated_file_beats_a_still_one(self):
        page = '<img src="%s"><img src="%s">' % (JPG % ("119374898", "aaa"), GIF % ("119374898", "bbb"))

        self.assertEqual(self.module.picture_for("119374898", page), GIF % ("119374898", "bbb"))

    def test_the_profiles_own_portrait_is_used_even_when_it_carries_no_id(self):
        # chokinglotus shows a Snap photo: no id in the URL, so the strip scan
        # alone would miss it and the card would stay on the still endpoint
        page = portrait_block(SNAP % "KGcPUJPxLH")

        self.assertEqual(self.module.picture_for("272737258", page), SNAP % "KGcPUJPxLH")

    def test_a_portrait_that_is_a_gif_keeps_its_animation(self):
        page = portrait_block(GIF % ("345204947", "bbb"))

        self.assertEqual(self.module.picture_for("345204947", page), GIF % ("345204947", "bbb"))

    def test_the_portrait_wins_over_a_file_further_down_the_page(self):
        # the strip below the block can still carry an old file of theirs; the
        # picture the profile currently shows is the one in the block
        strip = '<img src="%s">' % (GIF % ("272737258", "old"))
        page = portrait_block(SNAP % "new", strip)

        self.assertEqual(self.module.picture_for("272737258", page), SNAP % "new")

    def test_only_this_creators_own_file_counts(self):
        # the page carries a strip of other members: nothing of theirs is used,
        # and a page with no file of theirs at all says so the same way
        strip = '<img src="%s">' % (GIF % ("267761777", "ccc"))

        self.assertIsNone(self.module.picture_for("119374898", strip))
        self.assertIsNone(self.module.picture_for("119374898", "<html>nothing</html>"))


class ChoosingWhatACardShows(unittest.TestCase):
    def setUp(self):
        self.module = load()

    def page(self, html):
        return lambda _url: html

    def test_the_creators_own_file_is_used(self):
        card = entry("G59", "119374898", STILL % "119374898")
        page = self.page('<img src="%s">' % (GIF % ("119374898", "bbb")))

        self.assertEqual(self.module.resolve(card, opener=page), GIF % ("119374898", "bbb"))

    def test_a_working_animation_is_kept_when_the_page_shows_nothing(self):
        # Numen's profile carries no file the tool can read; their gif is current
        card = entry("Numen", "179356122", GIF % ("179356122", "ddd"))

        kept = self.module.resolve(card, opener=self.page("<html></html>"), ping=lambda _u: True)

        self.assertEqual(kept, GIF % ("179356122", "ddd"))

    def test_a_dead_animation_falls_back_to_the_id_endpoint(self):
        card = entry("Numen", "179356122", GIF % ("179356122", "ddd"))

        fell_back = self.module.resolve(card, opener=self.page("<html></html>"), ping=lambda _u: False)

        self.assertEqual(fell_back, STILL % "179356122")

    def test_an_unreadable_page_still_falls_back_cleanly(self):
        card = entry("scissors", "345204947", STILL % "345204947")

        def broken(_url):
            raise OSError("offline")

        self.assertEqual(self.module.resolve(card, opener=broken), STILL % "345204947")


    def test_the_record_names_the_picture_when_the_page_shows_none(self):
        # Numen's avatar page renders no portrait block, but the member record
        # still names the animation they show now -- newer than the one on the
        # card, which is why it is not simply kept because it still answers
        resized = ("https://webasset-akm.imvu.com/resized_image/duserimages/s300x300/tpreserve/"
                   "i%2Fcatalog%2Favatars%2F179356122_6887884746b1647df32a06.gif")
        file_itself = "https://userimages-akm.imvu.com/catalog/avatars/179356122_6887884746b1647df32a06.gif"
        card = entry("Numen", "179356122", GIF % ("179356122", "ddd"))
        page = self.page("<html></html>")

        def opener(url):
            return self.record(resized) if url == self.module.USER_URL.format(mid="179356122") else page(url)

        # the resizer names the file; the card shows the file, not the resizer
        self.assertEqual(self.module.resolve(card, opener=opener), file_itself)

    def test_an_unreadable_record_leaves_a_working_animation_alone(self):
        card = entry("Numen", "179356122", GIF % ("179356122", "ddd"))

        kept = self.module.resolve(
            card, opener=self.page("<html></html>"), ping=lambda _u: True
        )

        self.assertEqual(kept, GIF % ("179356122", "ddd"))

    def test_a_record_with_no_picture_falls_through_to_the_id_endpoint(self):
        card = entry("Numen", "179356122", STILL % "179356122")

        def opener(url):
            if url.startswith("https://api.imvu.com/"):
                return self.record("")
            return "<html></html>"

        self.assertEqual(self.module.resolve(card, opener=opener), STILL % "179356122")

    def record(self, thumb):
        """A member record as IMVU serves it, cut down to the field read."""
        url = "https://api.imvu.com/user/user-179356122"
        return json.dumps({
            "status": "success",
            "id": url,
            "denormalized": {url: {"data": {"username": "Numen", "thumbnail_url": thumb}}},
        })


class NamingTheFileBehindAResizedURL(unittest.TestCase):
    def setUp(self):
        self.module = load()

    def test_a_catalog_file_is_addressed_directly(self):
        resized = ("https://webasset-akm.imvu.com/resized_image/duserimages/s300x300/tpreserve/"
                   "i%2Fcatalog%2Fincludes%2Fmodules%2Fphpbb2%2Fimages%2Favatars%2F179356122_6887.gif")

        self.assertEqual(
            self.module.original_file(resized),
            "https://userimages-akm.imvu.com/catalog/includes/modules/phpbb2/images/avatars/179356122_6887.gif",
        )

    def test_a_snap_photo_keeps_the_resizer_url(self):
        # its userdata path does not say which userimages host holds the file,
        # and the resizer serves the identical bytes anyway
        resized = ("https://webasset-akm.imvu.com/resized_image/duserimages/s300x300/tpreserve/"
                   "i%2Fuserdata%2F72%2F73%2F72%2F58%2Fuserpics%2FSnap_KGcPUJPxLH1867225575.jpg")

        self.assertEqual(self.module.original_file(resized), resized)

    def test_anything_else_is_left_alone(self):
        plain = "https://userimages-akm.imvu.com/catalog/avatars/119374898_abc.gif"

        self.assertEqual(self.module.original_file(plain), plain)


class RewritingThePage(unittest.TestCase):
    def test_only_the_cards_that_moved_are_rewritten(self):
        html = row(
            entry("G59", "119374898", STILL % "119374898"),
            entry("chokinglotus", "272737258", STILL % "272737258"),
        )

        def opener(url):
            if url.endswith("G59"):
                return '<img src="%s">' % (GIF % ("119374898", "bbb"))
            return "<html></html>"

        updated, moved = load().refresh(html, opener=opener)

        self.assertEqual([name for name, _wanted in moved], ["G59"])
        self.assertEqual(updated.count(GIF % ("119374898", "bbb")), 1)
        # the card's own attributes survive the rewrite, and the untouched card
        # is byte-identical
        self.assertIn('<img src="%s" alt="" width="52" height="72"' % (GIF % ("119374898", "bbb")), updated)
        self.assertIn(STILL % "272737258", updated)


if __name__ == "__main__":
    unittest.main(verbosity=2)
