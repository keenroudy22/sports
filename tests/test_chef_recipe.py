import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import chef_recipe
import play_case

NOW = datetime(2026, 12, 21, 13, tzinfo=timezone.utc)
PLAY = {'id': 'NBA-reviewed-1-2-ast-over-fd', 'player': 'VJ Edgecombe', 'direction': 'over', 'line': 3.5, 'stat': 'ast',
        'book': 'FanDuel', 'odds': -114, 'riskUnits': 2, 'dailyChef': True, 'publishedAt': '2026-12-21T12:20:09Z',
        'kickoff': '2026-12-22T00:00:00Z',
        'sourceReview': {'why': "I like VJ Edgecombe over. He's averaging 5.3 assists without Joel Embiid.",
                         'case': ['VJ Edgecombe averaged 5.3 assists in 6 without Joel Embiid, up from 4.3 with him.',
                                  "VJ Edgecombe's share of Philly assists rose to 21% from 17%."],
                         'beats': 'Tyrese Maxey keeps the ball, and he had 3 in the first meeting.',
                         'countercase': 'PRIVATE desk words that must stay private.'}}
RECORD = {'nbaPicks': [{'id': 'a', 'dailyChefDay': '2026-12-01', 'result': 'win', 'units': None, 'odds': -125, 'riskUnits': 2},
                       {'id': 'b', 'dailyChefDay': '2026-12-02', 'result': 'loss', 'units': -2},
                       {'id': 'old', 'dailyChefDay': '2026-11-01', 'result': 'loss', 'units': -2},
                       {'id': 'c', 'result': 'win', 'units': 1}]}


class ChefRecipeTests(unittest.TestCase):
    def test_the_card_uses_public_words_only(self):
        text = chef_recipe.card(PLAY, chef_recipe.bet_words(PLAY), 'MON, DEC 21', ('Chef’s Picks 14-3', '+17.74u')).svg()
        self.assertIn('VJ EDGECOMBE OVER 3.5 ASSISTS', text)
        self.assertIn('WHAT BEATS US', text)
        self.assertNotIn('PRIVATE', text)

    def test_no_public_line_means_no_line_never_the_private_countercase(self):
        play = dict(PLAY, sourceReview={k: v for k, v in PLAY['sourceReview'].items() if k != 'beats'})
        text = chef_recipe.card(play, 'x over 3.5 assists', 'MON, DEC 21').svg()
        self.assertNotIn('WHAT BEATS US', text)
        self.assertNotIn('PRIVATE', text)

    def test_the_record_counts_each_chef_pick_since_the_start_once(self):
        self.assertEqual(chef_recipe.record_words(RECORD), ('Chef’s Picks 1-1', '-0.40u'))
        self.assertIsNone(chef_recipe.record_words({}))

    def test_only_a_chefs_pick_card_has_a_recipe(self):
        self.assertEqual(chef_recipe.key_for('nba-1-potd'), 'nba-1-recipe')
        self.assertIsNone(chef_recipe.key_for('nba-1'))
        self.assertIsNone(chef_recipe.picture(None))

    def test_a_football_chefs_pick_finds_its_recipe_from_its_plain_card(self):
        guid = 'CFB-2026-W1-mccown-under-218-5-passyds-fd'
        drawn = chef_recipe.key_for(guid.lower() + chef_recipe.CHEF)       # what the website draws (daily_potd.card_key)
        self.assertEqual(chef_recipe.key_for(chef_recipe.card_key(guid, guid)), drawn)
        self.assertEqual(chef_recipe.card_key('NBA-1', 'nba-1-potd'), 'nba-1-potd')

    def test_a_failed_lookup_leaves_the_post_with_its_one_card(self):
        with mock.patch('buffer_post.live_card_url', side_effect=OSError('down')):
            self.assertIsNone(chef_recipe.picture('nba-1-potd'))
        with mock.patch('buffer_post.live_card_url', return_value='https://x/r.png'), \
                mock.patch('buffer_post.ticket_art_live', return_value=True), \
                mock.patch('buffer_post.plain_art_live', return_value=True):
            self.assertEqual(chef_recipe.picture('nba-1-potd'), 'https://x/r.png')

    def drawn(self, play, posts=(), now=NOW, day='2026-12-21'):
        with tempfile.TemporaryDirectory() as folder, mock.patch('daily_potd.designation', return_value=day), \
                mock.patch('pick_card.render') as render:
            chef_recipe.render_due([play], folder, {'posts': list(posts)}, now, RECORD, log=lambda *_: None)
            return render.call_count

    def test_drawn_until_it_is_on_x_or_starts(self):
        self.assertEqual(self.drawn(PLAY), 1)
        self.assertEqual(self.drawn(PLAY, [{'id': PLAY['id'], 'sentAt': 'x'}]), 0)
        self.assertEqual(self.drawn(PLAY, now=datetime(2026, 12, 22, 1, tzinfo=timezone.utc)), 0)
        self.assertEqual(self.drawn(PLAY, day=None), 0)
        self.assertEqual(self.drawn(dict(PLAY, sourceReview={})), 0)

    def test_what_beats_us_needs_sourced_numbers_and_room(self):
        review = dict(PLAY['sourceReview'], sources=[{'fact': 'He had 3 in the first meeting; 5.3 in 6, 4.3 with, 21 from 17.'}])
        at = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
        self.assertIsNone(play_case.refusal(PLAY, review, at))
        self.assertIn('beats', play_case.refusal(PLAY, dict(review, beats='He had 9 in the first meeting here.'), at))
        self.assertIn('beats', play_case.refusal(PLAY, dict(review, beats='x' * 120), at))


if __name__ == '__main__':
    unittest.main()
