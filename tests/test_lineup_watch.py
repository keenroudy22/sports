"""Lineup news on every coming football game (owner, Dec 30: Kentucky's quarterback)."""
import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import lineup_watch as watch

NOW = datetime(2026, 12, 30, 1, tzinfo=timezone.utc)
GAME = {'id': 'CFB-1', 'league': 'CFB', 'kickoff': '2026-12-30T20:00Z', 'away': {'id': '213', 'abbreviation': 'PSU'}, 'home': {'id': '96', 'abbreviation': 'UK'}}
STORY = "Sources: Kentucky's Kenny Minchey expected to enter portal, miss Music City Bowl"


def feed(*headlines, at='2026-12-30T00:06:10Z'):
    return json.dumps({'articles': [{'headline': text, 'published': at} for text in headlines]})


class LineupWatch(unittest.TestCase):
    def go(self, body, state=None, now=NOW, sent=True):
        calls = []
        out = watch.run(now, [GAME], state or {}, lambda url: body if 'team=96' in url else feed(),
                        lambda title, text: calls.append((title, text)) or sent, log=lambda *_: None)
        return out, calls

    def test_real_headlines_are_read_and_list_stories_are_not(self):
        yes = [STORY, "Giants QB J.J. McCarthy has fractured thumb, to miss a 'few weeks'",
               'Sources: Dolphins QB Malik Willis to have season-ending core muscle surgery',
               'Raiders starting center Tyler Linderbaum needs season-ending bicep surgery', 'Matt Ponatoski to start for Kentucky']
        no = ['Tracking the best available players planning to transfer', '2026 CFP, bowl game picks: We predicted the score of every game',
              "Ian Rapoport: Giants haven't ruled out Jaxson Dart's return for the playoffs",
              'Saints contract incentives: Who could cash in, who could miss out?']
        self.assertEqual([row[1] for row in watch.stories(json.loads(feed(*yes, *no)), NOW)], yes)

    def test_quarterback_news_pings_once_and_retries_a_failed_send(self):
        body = feed('Kentucky QB Kenny Minchey to miss bowl')
        state, calls = self.go(body, sent=False)
        self.assertEqual(len(calls), 1)
        state, calls = self.go(body, state, NOW + timedelta(minutes=11))
        self.assertEqual(calls[0][0], 'QB news: PSU at UK')
        self.assertEqual(self.go(body, state, NOW + timedelta(minutes=30))[1], [])
        named = json.dumps({'articles': [{'headline': STORY, 'description': 'Kentucky quarterback Kenny Minchey is leaving.',
                                          'published': '2026-12-30T00:06:10Z'}]})
        self.assertEqual(len(self.go(named)[1]), 1, 'the summary says he is the quarterback')

    def test_it_reads_at_most_every_ten_minutes_and_keeps_other_news_for_the_desk(self):
        state, calls = self.go(feed(STORY))
        self.assertEqual(calls, [], 'no quarterback named, so no phone alert')
        self.assertEqual([row['headline'] for row in watch.waiting(state, {}, NOW)], [STORY])
        self.assertIs(self.go(feed(), state, NOW + timedelta(minutes=5))[0], state)

    def test_only_a_newer_finished_check_clears_a_story(self):
        state, _ = self.go(feed(STORY))
        check = lambda at, note='QB out': {'CFB-1': {'checkedAt': at, 'note': note}}
        self.assertEqual(len(watch.waiting(state, check('2026-12-29T12:00:00Z'), NOW)), 1)
        self.assertEqual(len(watch.waiting(state, check('2026-12-30T12:00:00Z', 'QB needs a pregame recheck'), NOW)), 1)
        self.assertEqual(watch.waiting(state, check('2026-12-30T12:00:00Z'), NOW), [])
        self.assertEqual(watch.waiting(state, {}, NOW + timedelta(days=1)), [], 'the game has started')

    def test_a_check_near_kickoff_goes_stale(self):
        at = datetime(2026, 12, 30, 15, tzinfo=timezone.utc)
        old = {'CFB-1': {'checkedAt': '2026-12-30T11:00:00Z', 'note': 'fine'}}
        self.assertEqual(len(watch.open_checks([GAME], old, at)), 1)
        old['CFB-1']['checkedAt'] = '2026-12-30T14:00:00Z'
        self.assertEqual(watch.open_checks([GAME], old, at), [])

    def test_a_dead_feed_does_not_raise(self):
        def fail(url):
            raise OSError
        out = watch.run(NOW, [GAME], {}, fail, lambda *_: True, log=lambda *_: None)
        self.assertEqual(out, {}, 'an unread feed never counts as a fresh read')


if __name__ == '__main__':
    unittest.main()
