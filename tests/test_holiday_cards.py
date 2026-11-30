import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import ticket_cards
import ticket_kit

HAT = '#D7262F'


def play(published):
    return dict(kind='player', player='Daniss Jenkins', featured=False, seriesLabel='BEST BET', away='DEN', home='DET',
                team='DET', team_colors={'DEN': ('#17241f', '#eef4ec'), 'DET': ('#17241f', '#eef4ec')},
                when='Dec 1 · 7:00 PM', side='OVER', line='3.5', market='reb', odds=-111, book='DraftKings', units=1,
                reason=None, published=published, photo=None, team_logo=None, away_logo=None, home_logo=None,
                chance=None, needs=None)


class HolidayCardTests(unittest.TestCase):
    """Owner, Nov 30: a creative theme for every holiday. December cards wear the holiday kitchen."""

    def test_december_is_read_in_eastern_time_from_the_cards_own_publish_time(self):
        self.assertEqual(ticket_kit.holiday('2026-12-01T06:00:00Z'), 'christmas')
        self.assertEqual(ticket_kit.holiday('2026-12-31T23:00:00-05:00'), 'christmas')
        self.assertIsNone(ticket_kit.holiday('2026-12-01T03:00:00Z'))      # still Nov 30 in the East
        self.assertIsNone(ticket_kit.holiday('2027-01-01T05:30:00Z'))
        self.assertIsNone(ticket_kit.holiday(None))
        self.assertIsNone(ticket_kit.holiday('2026-12-05T12:00:00'))        # no zone: stay plain
        self.assertIsNone(ticket_kit.holiday('not a time'))

    def test_a_december_play_card_gets_the_santa_hat_and_snow_and_november_stays_plain(self):
        december = ticket_cards.play_card(play('2026-12-01T16:00:00Z')).svg()
        november = ticket_cards.play_card(play('2026-11-30T23:00:00Z')).svg()
        self.assertIn(HAT, december)
        self.assertNotIn(HAT, november)
        self.assertGreater(december.count('fill="#FFFFFF"'), november.count('fill="#FFFFFF"') + 100)
        self.assertEqual(ticket_cards.play_card(play('2026-12-01T16:00:00Z')).svg(), december)   # same card, same art


class ExamplePayoutPrivacyTests(unittest.TestCase):
    def test_only_the_fifty_dollar_example_payout_is_allowed(self):
        import social_style
        self.assertEqual(social_style.privacy_issues('+402\n$50 PAYS\n$251\nORDER UP'), [])
        self.assertEqual(social_style.privacy_issues('$50 pays $1,250'), [])
        for private in ('I put $100 on it', '$50 PAYS $251 and I bet $20', '$40 PAYS $201', 'won 300 dollars'):
            self.assertTrue(social_style.privacy_issues(private), private)


if __name__ == '__main__':
    unittest.main()
