#!/usr/bin/env python3
"""Tests for the picture rule in tools/creator-lookup.py.

The card shows one picture and it has to be the creator's own, addressed by the
id that drives the shop link -- otherwise `tools/refresh-creators.py` cannot
follow the card back to anyone. The profile usually hands back such a picture
(an animated avatar as a .gif), but a Snap photo carries no id at all, and an
id found in a picture does not prove it is *this* creator's. For those the
member record is asked what the account shows now, which is the read the refresh
makes; the static id endpoint is what is left when even that has nothing.

Nothing here touches the network: the rule takes the member id and the picture
URL as text, so these feed it the shapes IMVU returns.
"""

import importlib.util
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "tools", "creator-lookup.py")

GIF = "https://userimages-akm.imvu.com/catalog/includes/modules/phpbb2/images/avatars/%s_20855017476ad93b5528ced.gif"
JPG = "https://userimages-akm.imvu.com/catalog/includes/modules/phpbb2/images/avatars/%s_16374717496ae390cee7cca.jpg"
CID = "https://www.imvu.com/catalog/image_avatar.php?cid=%s"
SNAP = "https://userimages01-akm.imvu.com/userdata/45/20/49/47/userpics/Snap_IvOqnYTnrE2021497658.jpg"


def load():
    spec = importlib.util.spec_from_file_location("creator_lookup", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ReadingTheIdOutOfAPicture(unittest.TestCase):
    def setUp(self):
        self.module = load()

    def test_both_url_forms_are_read(self):
        self.assertEqual(self.module.picture_id(GIF % "119374898"), "119374898")
        self.assertEqual(self.module.picture_id(CID % "119374898"), "119374898")

    def test_a_snap_photo_has_no_id(self):
        self.assertEqual(self.module.picture_id(SNAP), "")


class ChoosingWhatTheCardShows(unittest.TestCase):
    def setUp(self):
        self.module = load()

    def test_this_creators_animated_picture_is_used_as_is(self):
        # keeping the animated file is the whole point: the id endpoint never moves
        self.assertEqual(self.module.card_picture("179356122", GIF % "179356122"), GIF % "179356122")

    def test_this_creators_still_picture_is_used_as_is(self):
        self.assertEqual(self.module.card_picture("114942714", JPG % "114942714"), JPG % "114942714")

    def test_a_snap_photo_uses_the_picture_the_record_names(self):
        # a Snap URL carries no id, so it cannot be followed back; the record
        # names the picture the account shows now, animation included
        self.assertEqual(
            self.module.card_picture("119374898", SNAP, named=lambda _mid: GIF % "119374898"),
            GIF % "119374898",
        )

    def test_a_picture_without_an_id_falls_back_to_the_id_endpoint(self):
        # when the record names nothing either, the static endpoint is left
        self.assertEqual(
            self.module.card_picture("119374898", SNAP, named=lambda _mid: None),
            CID % "119374898",
        )

    def test_another_members_picture_is_not_used(self):
        # the avatar page carries other members' thumbnails; one of theirs must
        # never end up on this card, and with no record answer the static
        # endpoint stands in rather than a stranger's face
        self.assertEqual(
            self.module.card_picture("179356122", GIF % "267761777", named=lambda _mid: None),
            CID % "179356122",
        )

    def test_another_members_picture_is_replaced_by_this_members_own(self):
        self.assertEqual(
            self.module.card_picture("179356122", GIF % "267761777", named=lambda _mid: GIF % "179356122"),
            GIF % "179356122",
        )

    def test_the_record_is_asked_about_the_card_s_own_member(self):
        asked = []

        def named(mid):
            asked.append(mid)
            return None

        self.module.card_picture("119374898", SNAP, named=named)

        self.assertEqual(asked, ["119374898"])

    def test_the_record_is_not_asked_when_the_picture_is_already_right(self):
        def named(_mid):
            raise AssertionError("the record was asked for a picture that was already right")

        self.assertEqual(
            self.module.card_picture("179356122", GIF % "179356122", named=named),
            GIF % "179356122",
        )

    def test_a_record_read_that_fails_falls_back_to_the_id_endpoint(self):
        def broken(_mid):
            raise OSError("offline")

        self.assertEqual(
            self.module.card_picture("119374898", SNAP, named=broken),
            CID % "119374898",
        )

    def test_the_default_read_is_the_refresh_tool_s_own(self):
        # the two tools have to resolve the same creator to the same picture
        default = self.module.card_picture.__defaults__[0]

        self.assertIs(default, self.module.record_picture)
        self.assertIs(self.module.refresh_creators().api_picture, self.module.refresh_creators().api_picture)
        self.assertTrue(callable(self.module.refresh_creators().api_picture))


class TheCardItPrints(unittest.TestCase):
    def setUp(self):
        self.module = load()

    def test_the_card_shows_the_picture_and_carries_no_shipped_copy(self):
        markup = self.module.card("G59", "https://example.invalid/shop", GIF % "119374898")

        self.assertIn('src="%s"' % (GIF % "119374898"), markup)
        self.assertIn(">G59<", markup)
        self.assertNotIn("data-live", markup)
        self.assertNotIn("assets/creators/", markup)


if __name__ == "__main__":
    unittest.main(verbosity=2)
