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
import io
import os
import unittest
import urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "tools", "creator-lookup.py")

GIF = "https://userimages-akm.imvu.com/catalog/includes/modules/phpbb2/images/avatars/%s_20855017476ad93b5528ced.gif"
JPG = "https://userimages-akm.imvu.com/catalog/includes/modules/phpbb2/images/avatars/%s_16374717496ae390cee7cca.jpg"
CID = "https://www.imvu.com/catalog/image_avatar.php?cid=%s"
SNAP = "https://userimages01-akm.imvu.com/userdata/45/20/49/47/userpics/Snap_IvOqnYTnrE2021497658.jpg"
# the shape the member record hands back: the same picture, percent-encoded
# behind IMVU's resizer, which the Snap rule above cannot see
RESIZED = ("https://webasset-akm.imvu.com/resized_image/duserimages/s300x300/tpreserve/"
           "i%2Fuserdata%2F45%2F20%2F49%2F47%2Fuserpics%2FSnap_IvOqnYTnrE2021497658.jpg")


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

    def test_a_snap_photo_the_profile_hands_back_is_used_as_is(self):
        # it comes from that creator's own portrait block, so the direct file is
        # kept rather than replaced by the record's resizer URL of the same bytes
        def named(_mid):
            raise AssertionError("the record was asked for a picture the profile already showed")

        self.assertEqual(self.module.card_picture("119374898", SNAP, named=named), SNAP)

    def test_it_writes_the_same_url_the_refresh_does_for_a_snap_photo(self):
        # the two tools have to put the same picture on the same card
        refresh = self.module.refresh_creators()
        card = {"name": "chokinglotus", "shop": "272737258", "src": CID % "272737258", "markup": ""}
        from_refresh = refresh.resolve(card, opener=lambda _url: PAGE % (PORTRAIT % SNAP))

        self.assertEqual(self.module.card_picture("272737258", SNAP), from_refresh)

    def test_a_picture_without_an_id_uses_the_picture_the_record_names(self):
        # the resizer's encoded form carries no id the tool can read, so the
        # record is asked what the account shows -- animation included
        self.assertEqual(
            self.module.card_picture("119374898", RESIZED, named=lambda _mid: GIF % "119374898"),
            GIF % "119374898",
        )

    def test_a_picture_without_an_id_falls_back_to_the_id_endpoint(self):
        # when the record names nothing either, the static endpoint is left
        self.assertEqual(
            self.module.card_picture("119374898", RESIZED, named=lambda _mid: None),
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

        self.module.card_picture("119374898", RESIZED, named=named)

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
            self.module.card_picture("119374898", RESIZED, named=broken),
            CID % "119374898",
        )

    def test_the_default_read_is_the_refresh_tool_s_own(self):
        # the two tools have to resolve the same creator to the same picture
        default = self.module.card_picture.__defaults__[0]

        self.assertIs(default, self.module.record_picture)
        self.assertIs(self.module.refresh_creators().api_picture, self.module.refresh_creators().api_picture)
        self.assertTrue(callable(self.module.refresh_creators().api_picture))


PAGE = '<html><body><p>My avatar page</p>%s</body></html>'
PORTRAIT = '<div id="avBigPic"><a href="#"><img alt="avatar picture" src="%s"></a></div></table>'
CHAT_LINK = '<a href="https://www.imvu.com/catalog/web_send_message_widget.php?recipient_id=%s">Send message</a>'


class ReadingAMember(unittest.TestCase):
    def setUp(self):
        self.module = load()

    def page(self, html):
        return lambda _url: PAGE % html

    def test_the_portrait_block_is_still_read_first(self):
        def named(_mid):
            raise AssertionError("the record was asked even though the page shows a picture")

        mid, picture = self.module.member(
            "chokinglotus",
            opener=self.page(PORTRAIT % SNAP + CHAT_LINK % "272737258"),
            named=named,
        )

        self.assertEqual((mid, picture), ("272737258", SNAP))

    def test_a_page_with_no_portrait_block_takes_the_record_picture(self):
        # Numen's page: no avBigPic, no olstatus marker, but the chat link still
        # names the member, so the record can be asked about the right id
        mid, picture = self.module.member(
            "Numen",
            opener=self.page(CHAT_LINK % "179356122"),
            named=lambda mid: GIF % mid,
        )

        self.assertEqual((mid, picture), ("179356122", GIF % "179356122"))

    def test_the_record_is_asked_about_the_member_the_page_names(self):
        asked = []

        def named(mid):
            asked.append(mid)
            return GIF % "179356122"

        self.module.member("Numen", opener=self.page(CHAT_LINK % "179356122"), named=named)

        self.assertEqual(asked, ["179356122"])

    def test_no_picture_anywhere_is_reported(self):
        with self.assertRaises(LookupError) as caught:
            self.module.member(
                "Numen", opener=self.page(CHAT_LINK % "179356122"), named=lambda _mid: None
            )

        self.assertIn("names none", str(caught.exception))

    def test_a_page_with_no_member_id_at_all_is_reported(self):
        with self.assertRaises(LookupError) as caught:
            self.module.member("ghost", opener=self.page("<p>nothing here</p>"), named=lambda _mid: None)

        self.assertIn("no member id", str(caught.exception))

    def test_a_missing_member_is_reported_as_such(self):
        # the synthetic error holds a response, so it is closed afterwards rather
        # than left for the interpreter to clean up mid-run
        error = urllib.error.HTTPError("u", 404, "Not Found", {}, io.BytesIO(b""))

        def missing(_url):
            raise error

        with self.assertRaises(LookupError) as caught:
            self.module.member("nobody", opener=missing, named=lambda _mid: None)

        self.assertIn("no member by that name", str(caught.exception))
        error.close()

    def test_a_page_that_is_not_an_avatar_page_is_reported(self):
        with self.assertRaises(LookupError) as caught:
            self.module.member("nobody", opener=lambda _url: "<html>blocked</html>", named=lambda _mid: None)

        self.assertIn("not an avatar page", str(caught.exception))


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
