import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import story_digest
import x_story

NOW = datetime(2026, 12, 2, 15, 0, tzinfo=timezone.utc)
TEXT = ("Pistons are without Cade Cunningham and Jalen Duren tonight.\n\n"
        "Books already moved Paul Reed's rebounds from 7.5 to 6.5. I'm watching his minutes.\n\n21+ only")
DIGEST = {'streaks': [], 'out': [
    {'id': 'out:1:401910064', 'numbers': [], 'player': 'Cade Cunningham'},
    {'id': 'out:2:401910064', 'numbers': [], 'player': 'Jalen Duren'}],
    'moves': [{'id': 'move:9:reb:FanDuel', 'player': 'Paul Reed',
               'numbers': story_digest.numbers_of(7.5, 6.5, 1.0, -120, -105)}]}
LEADS = ['out:1:401910064', 'out:2:401910064', 'move:9:reb:FanDuel']


class XStory(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.conf = Path(temp.name)

    def spec(self, **change):
        return dict({'subject': 'Paul Reed', 'angle': 'injury ripple', 'text': TEXT, 'leads': LEADS}, **change)

    def queue(self, spec, digest=DIGEST):
        return x_story.queue(spec, self.conf, NOW, digest)

    def test_a_verified_story_queues_and_is_checked_again_before_scheduling(self):
        story, held = self.queue(self.spec())
        self.assertIsNone(held)
        self.assertEqual(story['key'], 'story:2026-12-02:1')
        posts = x_story.posts(self.conf, {'posts': []}, NOW, DIGEST)
        self.assertEqual([(p['key'], p['kind'], p['card']) for p in posts], [('story:2026-12-02:1', 'story', None)])
        self.assertEqual(x_story.posts(self.conf, {'posts': [{'id': 'story:2026-12-02:1'}]}, NOW, DIGEST), [])
        self.assertEqual(x_story.posts(self.conf, {'posts': []}, NOW + timedelta(hours=7), DIGEST), [])
        # The line moved again before scheduling: the story is dropped, never posted with a stale number.
        moved = dict(DIGEST, moves=[dict(DIGEST['moves'][0], numbers=story_digest.numbers_of(7.5, 5.5, 2.0))])
        dropped = []
        self.assertEqual(x_story.posts(self.conf, {'posts': []}, NOW, moved, log=dropped.append), [])
        self.assertIn('Numbers not in the cited leads: 6.5', dropped[0])

    def test_every_number_must_come_from_a_cited_current_lead(self):
        self.assertIn('Numbers not in the cited leads: 5.5', self.queue(self.spec(text=TEXT.replace('6.5', '5.5')))[1])
        self.assertIn('Numbers not in the cited leads', self.queue(self.spec(leads=LEADS[:2]))[1])
        self.assertIn('no longer current', self.queue(self.spec(leads=['move:404:reb:FanDuel']))[1])
        self.assertIn('Cite at least one lead', self.queue(self.spec(leads=[]))[1])

    def test_text_rules_hold(self):
        self.assertIn('21+ only', self.queue(self.spec(text=TEXT.replace('\n\n21+ only', '')))[1])
        self.assertIn('no links', self.queue(self.spec(text=TEXT.replace("I'm watching", 'https://x.co')))[1])

    def test_a_story_only_leans_on_a_play_we_posted_today(self):
        import x_post
        sent = {'posts': [{'id': 'NBA-reviewed-1', 'sentAt': x_story.gates.stamp(NOW), 'queuedText': 'Paul Reed OVER 6.5 rebounds'}]}
        lean = TEXT.replace("I'm watching", 'I lean over. I was watching')
        self.assertNotEqual(lean, TEXT)
        with patch.object(x_post, 'load_log', return_value=sent):
            self.assertIn("it's a play", self.queue(self.spec(text=lean))[1])
            self.assertIn("it's a play", self.queue(self.spec(text=lean, play='NBA-reviewed-2'))[1])
            self.assertIsNone(self.queue(self.spec(text=lean, play='NBA-reviewed-1'))[1])
        for words in ("More minutes, same number. I lean over.", "I'm on the over.", 'I like the under here.', "I'd take the over",
                      "I'm taking it"):
            self.assertTrue(x_story.LEAN.search(words), words)
        for words in ("The book caught up. I'm leaving 8.5 alone.", 'Anyone still taking the over? 👇', 'I like this matchup.',
                      "I'm watching his minutes."):
            self.assertIsNone(x_story.LEAN.search(words), words)

    def test_three_a_day_and_one_per_subject(self):
        self.queue(self.spec())
        self.assertIn('already had a story', self.queue(self.spec())[1])
        self.queue(self.spec(subject='Pistons'))
        self.queue(self.spec(subject='Reed again'))
        self.assertIn('cap is 3', self.queue(self.spec(subject='Fourth'))[1])


class Digest(unittest.TestCase):
    def test_streak_counts_from_the_latest_game(self):
        self.assertEqual(story_digest.streak([10, 30, 26, 27, 31], 25.5, 'over'), 4)
        self.assertEqual(story_digest.streak([30, 20], 25.5, 'under'), 1)
        self.assertEqual(story_digest.streak([30, 20], 25.5, 'over'), 0)

    def test_lead_numbers_cover_how_a_post_prints_them(self):
        from datetime import datetime as dt
        from zoneinfo import ZoneInfo
        numbers = story_digest.numbers_of(6, 25.5, 11, 19, -112, dt(2026, 12, 2, 19, 30, tzinfo=ZoneInfo('America/New_York')))
        for printed in ('6', '25.5', '11', '19', '-112', '112', '7', '7:30'):
            self.assertIn(printed, numbers)


if __name__ == '__main__':
    unittest.main()


class MoveWhy(unittest.TestCase):
    def test_a_move_carries_last_five_average_and_teammates_out(self):
        import json as _json
        rows = [{'athleteId': '9', 'stat': 'pts', 'eventId': 'NBA-1', 'team': '3', 'kickoff': '2026-12-01T00:00:00Z',
                 'seasonHistory': {'values': [20, 22, 18, 25, 30, 27]}}]
        moves = [{'athleteId': '9', 'statKey': 'pts', 'numbers': ['20.5', '22.5']}]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'injuries.json'
            path.write_text(_json.dumps({'gameAvailability': {'1': {'rows': [
                {'name': 'Dejounte Murray', 'status': 'Out', 'team': '3'},
                {'name': 'Other Team', 'status': 'Out', 'team': '4'}]}}}))
            out = story_digest.enrich(moves, rows, path)
        self.assertEqual(out[0]['last5'], [22, 18, 25, 30, 27])
        self.assertEqual(out[0]['seasonAverage'], 23.7)
        self.assertEqual(out[0]['teammatesOut'], ['Dejounte Murray'])
        for printed in ('25', '30', '23.7', '22.5'):
            self.assertIn(printed, out[0]['numbers'])
