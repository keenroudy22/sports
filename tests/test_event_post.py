"""Event posts always carry a card (owner, Dec 9: "just words will never get attraction")."""
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import event_post
import ticket_cards
import ticket_kit

STATE = {'course': 'Amuse-bouche', 'step': 1, 'stake': 50, 'banked': 0}


class MenuBoardTests(unittest.TestCase):
    def test_board_shows_the_next_course_and_only_fixed_targets(self):
        card = ticket_cards.menu_board_card(dict(STATE, kicker='Course 1 comes out Thursday'))
        self.assertEqual(ticket_kit.qa(card, 'board'), [])
        svg = card.svg()
        ET.fromstring(svg)
        for words in ('COURSE 1 COMES OUT THURSDAY', '$50 NEXT', '$500', '$1,000', 'ONE SHOT'):
            self.assertIn(words, svg)

    def test_board_after_dessert_aims_at_the_nightcap(self):
        card = ticket_cards.menu_board_card({'course': 'Coffee', 'step': 7, 'stake': 517.6, 'banked': 0,
                                             'kicker': 'Dessert is served'})
        self.assertEqual(ticket_kit.qa(card, 'board'), [])
        self.assertIn('THE NIGHTCAP IS $1,000', card.svg())


class EventTextTests(unittest.TestCase):
    def test_menu_amounts_pass_and_any_other_dollar_figure_is_refused(self):
        amounts = event_post.allowed_amounts(STATE)
        ok = "Course 1 of the Christmas Tasting Menu is tonight. $50 rides toward $500.\n\n21+ only"
        self.assertEqual([p for p in event_post.check_text(ok, amounts) if 'dollar' in p], [])
        bad = "Course 1 is tonight. I put $200 on it.\n\n21+ only"
        self.assertTrue(any('dollar' in p for p in event_post.check_text(bad, amounts)))
        self.assertTrue(any('dollar' in p for p in event_post.check_text(ok)))

    def test_secret_santa_never_goes_public(self):
        self.assertIn('Secret Santa never goes public', event_post.check_text('Secret Santa is cooking.\n\n21+ only'))

    def test_a_missing_image_stops_before_anything_posts(self):
        with TemporaryDirectory() as folder:
            text = Path(folder) / 'post.txt'
            text.write_text('Soup Bowls start Friday.\n\n21+ only', encoding='utf-8')
            with patch.object(event_post, 'publish') as publish, self.assertRaises(SystemExit):
                event_post.main(['--key', 'soup:2026-12-18', '--text-file', str(text),
                                 '--image', str(Path(folder) / 'none.png'), '--go'])
            publish.assert_not_called()

    def test_check_only_without_go(self):
        with TemporaryDirectory() as folder:
            text = Path(folder) / 'post.txt'
            text.write_text('Soup Bowls start Friday.\n\n21+ only', encoding='utf-8')
            png = Path(folder) / 'card.png'
            png.write_bytes(b'\x89PNG\r\n\x1a\n' + b'0' * 32)
            with patch.object(event_post, 'publish') as publish, patch('builtins.print'):
                event_post.main(['--key', 'soup:2026-12-18', '--text-file', str(text), '--image', str(png)])
            publish.assert_not_called()


if __name__ == '__main__':
    unittest.main()
