"""One-tap DraftKings links under plays in Discord (owner, Dec 2)."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import discord_post
import slip_links

PLAY = {'id': 'NBA-reviewed-1', 'league': 'NBA', 'player': "De'Aaron Fox", 'stat': 'pts', 'direction': 'under', 'line': 14.5,
        'book': 'DraftKings', 'period': 'full_game', 'kickoff': '2026-12-03T01:00:00Z', 'odds': -122}
ROW = {'sportsbook': 'draftkings', 'league': 'nba', 'is_live': False, 'is_active': True, 'market_type': 'player_points',
       'selection_type': 'under', 'line': 14.5, 'player_name': "De'Aaron Fox", 'event_start_time': '2026-12-03T01:00Z',
       'external_event_id': '35116440', 'selection_id': '0QA394491521#2390660983_13L42648Q1-23932598Q20'}
URL = 'https://sportsbook.draftkings.com/event/35116440?outcomes=0QA394491521%232390660983_13L42648Q1-23932598Q20'


def feed(*pages):
    calls = []

    def fetch(path, secret, **params):
        calls.append(params)
        rows = pages[len(calls) - 1]
        more = len(calls) < len(pages)
        return {'data': rows, 'pagination': {'has_more': more, 'next_cursor': f'c{len(calls)}' if more else None}}
    fetch.calls = calls
    return fetch


def link(fetch, play=PLAY):
    return slip_links.link(play, fetch=fetch, sleep=lambda _: None, secret='k')


class SlipLinks(unittest.TestCase):
    def test_the_exact_posted_price_gets_the_books_own_link(self):
        fetch = feed([dict(ROW, player_name='Someone Else')], [ROW])
        self.assertEqual(link(fetch), URL)
        self.assertEqual([c['cursor'] for c in fetch.calls], [None, 'c1'])
        self.assertEqual(fetch.calls[0]['market'], 'player_points')

    def test_anything_that_is_not_the_posted_price_gets_no_link(self):
        for change in ({'line': 15.5}, {'selection_type': 'over'}, {'player_name': 'Dylan Harper'}, {'is_active': False},
                       {'is_live': True}, {'market_type': 'player_assists'}, {'sportsbook': 'fanduel'},
                       {'event_start_time': '2026-12-04T01:00Z'}, {'selection_id': 'x"><script>'}, {'external_event_id': None},
                       {'period': '1st quarter'}):
            self.assertIsNone(link(feed([dict(ROW, **change)])), change)
        self.assertIsNone(link(feed([ROW, dict(ROW, selection_id='0QA1#2_3')])))          # two answers is no answer
        self.assertIsNone(link(feed([ROW]), dict(PLAY, book='FanDuel')))
        self.assertIsNone(link(feed([ROW]), dict(PLAY, legs=[{}, {}])))

    def test_a_broken_feed_never_stops_the_play(self):
        def broken(*_, **__):
            raise OSError('down')
        self.assertIsNone(link(broken))
        with patch.object(slip_links, 'key', return_value=None):
            self.assertIsNone(slip_links.link(PLAY, fetch=broken))

    def test_discord_carries_the_link_above_the_age_line_and_posts_without_it_too(self):
        import nba_trial_runtime as nba
        now = datetime(2026, 12, 2, 18, 30, tzinfo=timezone.utc)
        for found in (slip_links.WORDS.format(book='DraftKings', url=URL), None):
            entry = {'id': PLAY['id'], 'kind': 'buffer:nba-trial', 'nbaPick': True,
                     'discord': {'state': 'pending', 'destination': 'plays', 'readyAt': '2026-12-02T18:25:17Z',
                                 'text': "NBA Picks\nDe'Aaron Fox UNDER 14.5 points (-122, DraftKings)\n\n21+ only"}}
            bodies = []

            def send(url, body, headers):
                bodies.append(body)
                return 200, b'{"id": "1577736152843157585"}'
            with patch.object(nba, 'public_rows', return_value=[PLAY]), patch.object(nba, 'current_match', return_value=True):
                failed = discord_post.mirror_sent({'posts': [entry]}, now, url='plays', wins_url='wins', send=send,
                                                  slip=lambda play: found, log=lambda *_: None)
            self.assertEqual((failed, entry['discord']['state']), ([], 'sent'))
            text = bodies[0]['content']
            self.assertTrue(text.endswith('\n\n21+ only'))
            self.assertEqual(text.count('21+ only'), 1)
            self.assertEqual(f'(<{URL}>)' in text, bool(found))
            self.assertEqual(entry['discord'].get('slipLink'), True if found else None)


if __name__ == '__main__':
    unittest.main()
