"""One-tap DraftKings links under plays in Discord (owner, Dec 2)."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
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


TICKET = {'id': 'NBA-2026-12-02-fun-1', 'league': 'NBA', 'book': 'DraftKings', 'legs': [
    {'gameId': 'NBA-1', 'player': 'Cam Spencer', 'market': 'pts', 'direction': 'over', 'line': 7.5, 'alternate': True,
     'book': 'DraftKings', 'period': 'full_game', 'kickoff': '2026-12-03T00:00:00Z'},
    {'gameId': 'NBA-2', 'player': 'John Collins', 'market': 'ast', 'direction': 'under', 'line': 1.5, 'alternate': False,
     'book': 'DraftKings', 'period': 'full_game', 'kickoff': '2026-12-03T00:00:00Z'}]}


def leg_row(name, market, side, line, event, game, pick):
    return dict(ROW, player_name=name, market_type=market, selection_type=side, line=line, external_event_id=event,
                event_id=game, selection_id=pick, event_start_time='2026-12-03T00:00Z')


SPENCER_MAIN = leg_row('Cam Spencer', 'player_points', 'over', 9.5, '35116313', 'game-a', '0QA1#1_1')
SPENCER = leg_row('Cam Spencer', 'player_points', 'over', 7.5, '35116313', 'game-a', '0QA1#2_2')
COLLINS = leg_row('John Collins', 'player_assists', 'under', 1.5, '35116314', 'game-b', '0QA2#3_3')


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

    def test_a_ticket_link_carries_every_leg_or_there_is_no_link(self):
        fetch = feed([SPENCER_MAIN, COLLINS], [SPENCER])
        self.assertEqual(link(fetch, TICKET), 'https://sportsbook.draftkings.com/?outcomes=0QA1%232_2+0QA2%233_3')
        self.assertEqual([(c['is_main_line'], c.get('event_id'), c['market']) for c in fetch.calls],
                         [('true', None, 'player_assists,player_points'), ('false', 'game-a', 'player_points')])
        self.assertIsNone(link(feed([SPENCER_MAIN, COLLINS], [dict(SPENCER, line=8.5)]), TICKET))      # one leg is gone
        self.assertIsNone(link(feed([COLLINS]), TICKET))                                            # his game never turned up
        same = dict(TICKET, legs=[dict(leg, gameId='NBA-1') for leg in TICKET['legs']])
        self.assertIsNone(link(feed([SPENCER_MAIN, COLLINS], [SPENCER]), same))                     # a same-game parlay is priced as one
        mixed = dict(TICKET, legs=[TICKET['legs'][0], dict(TICKET['legs'][1], book='FanDuel')])
        self.assertIsNone(link(feed([SPENCER_MAIN, COLLINS], [SPENCER]), mixed))

    def test_a_posted_main_number_is_read_to_the_last_page(self):
        over = dict(ROW, selection_type='over', event_id='game-c')
        fetch = feed([over], [dict(ROW, event_id='game-c')])
        self.assertEqual(link(fetch), URL)
        self.assertEqual([c['is_main_line'] for c in fetch.calls], ['true', 'true'])

    def test_football_straights_use_the_same_link(self):
        play = {'id': 'NFL-2026-W12-tremble', 'league': 'NFL', 'title': 'Tommy Tremble UNDER 2.5 receptions', 'market': 'rec',
                'direction': 'under', 'line': 2.5, 'book': 'DraftKings', 'kickoff': '2026-12-04T01:15:00Z'}
        row = dict(ROW, league='nfl', player_name='Tommy Tremble', market_type='player_receptions', line=2.5,
                   event_start_time='2026-12-04T01:15Z')
        fetch = feed([row])
        self.assertEqual(link(fetch, play), URL)
        self.assertEqual(fetch.calls[0]['league'], 'nfl')

    def test_the_x_reply_fits_and_says_to_check_the_price(self):
        import x_post
        ticket = link(feed([SPENCER_MAIN, COLLINS], [SPENCER]), TICKET)
        for play, url in ((PLAY, URL), (TICKET, ticket)):
            text = slip_links.reply(play, url)
            self.assertIn(url, text)
            self.assertIn('Check the price', text)
            self.assertLessEqual(x_post.tweet_length(text), x_post.LIMIT)
        self.assertIsNone(slip_links.reply(dict(PLAY, book='FanDuel')))

    def test_a_fanduel_play_gets_the_same_line_at_draftkings_with_its_price(self):
        import x_post
        fanduel = dict(PLAY, book='FanDuel')
        kwargs = dict(sleep=lambda _: None, secret='k')
        row = dict(ROW, odds_american=-128)
        self.assertEqual(slip_links.twin(fanduel, fetch=feed([row]), **kwargs), (URL, -128, True))
        text = slip_links.reply(fanduel, fetch=feed([row]), **kwargs)
        self.assertTrue(text.startswith(f'👉 Same line at DraftKings (-128), but FanDuel has the better price:\n{URL}'))
        self.assertLessEqual(x_post.tweet_length(text), x_post.LIMIT)
        self.assertIn(f'Same line at DraftKings (-128): [open it](<{URL}>)', slip_links.line(fanduel, fetch=feed([row]), **kwargs))
        self.assertEqual(slip_links.saved(text), {'slipUrl': URL, 'slipWorse': True})
        self.assertEqual(slip_links.saved(slip_links.line(fanduel, fetch=feed([row]), **kwargs)), {'slipUrl': URL, 'slipWorse': True})
        self.assertEqual(slip_links.twin(fanduel, fetch=feed([dict(row, odds_american=-115)]), **kwargs), (URL, -115, False))
        self.assertNotIn('better price', slip_links.line(fanduel, fetch=feed([dict(row, odds_american=-115)]), **kwargs))
        self.assertEqual(slip_links.twin(fanduel, fetch=feed([dict(row, odds_american=-150)]), **kwargs), (URL, -150, True))
        for change in ({'odds_american': -350}, {'odds_american': None}, {'line': 15.5}, {'selection_type': 'over'}):
            self.assertEqual(slip_links.twin(fanduel, fetch=feed([dict(row, **change)]), **kwargs), (None, None, None), change)
        self.assertEqual(slip_links.twin(PLAY, fetch=feed([row]), **kwargs), (None, None, None))           # DraftKings has its own link

    def test_a_fanduel_ticket_needs_every_leg_and_never_prints_a_price_we_worked_out(self):
        ticket = dict(TICKET, book='FanDuel', odds=110, legs=[dict(leg, book='FanDuel') for leg in TICKET['legs']])
        pages = lambda cut: feed([SPENCER_MAIN, dict(COLLINS, odds_american=cut)], [dict(SPENCER, odds_american=-250)])
        kwargs = dict(sleep=lambda _: None, secret='k')
        url = 'https://sportsbook.draftkings.com/?outcomes=0QA1%232_2+0QA2%233_3'
        self.assertEqual(slip_links.twin(ticket, fetch=pages(-200), **kwargs), (url, None, False))
        self.assertTrue(slip_links.reply(ticket, fetch=pages(-200), **kwargs).startswith(f'👉 Same legs at DraftKings:\n{url}'))
        self.assertEqual(slip_links.twin(ticket, fetch=pages(-400), **kwargs), (url, None, True))         # pays far less there
        one_leg = feed([SPENCER_MAIN, dict(COLLINS, odds_american=-200)], [])
        self.assertEqual(slip_links.twin(ticket, fetch=one_leg, **kwargs), (None, None, None))

    def test_open_plays_without_a_button_keep_being_tried(self):
        now = datetime(2026, 12, 2, 18, tzinfo=timezone.utc)
        later, over = '2026-12-03T00:00:00Z', '2026-12-02T17:00:00Z'
        plays = [dict(id='fd', kickoff=later), dict(id='dk', kickoff=later), dict(id='has', kickoff=later),
                 dict(id='started', kickoff=over), dict(id='graded', kickoff=later, result='win')]
        posts = [dict(id='has', slipReply=f'one tap {URL}'), dict(id='dk', slipReply='The facts only.'), dict(id='fd'),
                 dict(id='started'), dict(id='graded'), dict(id='story')]
        asked = []

        def own(play):
            asked.append(play['id'])
            return URL if play['id'] == 'dk' else None
        found = slip_links.fill(posts, plays, now, link=own, twin=lambda play: (None, None, None), log=lambda *_: None)
        self.assertEqual((found, asked), (1, ['fd', 'dk']))
        self.assertEqual(posts[1]['slipUrl'], URL)
        self.assertEqual(posts[1]['slipReply'], 'The facts only.')          # what went out on X stays as it was
        again = dict(link=own, log=lambda *_: None)
        slip_links.fill(posts, plays, now + timedelta(minutes=10), twin=lambda play: (None, None, None), **again)
        self.assertEqual(asked, ['fd', 'dk'])                                # not asked again so soon
        self.assertEqual(slip_links.fill(posts, plays, now + timedelta(minutes=30), twin=lambda play: (URL, -113, True), **again), 1)
        self.assertEqual((posts[2]['slipUrl'], posts[2]['slipWorse']), (URL, True))
        import build_site
        self.assertEqual(build_site.slip_urls(posts), {'has': URL, 'dk': URL, 'fd': URL})
        self.assertEqual(build_site.slip_worse(posts), {'fd': True})

    def test_the_address_is_read_back_out_of_the_discord_words(self):
        self.assertEqual(slip_links.url_in(slip_links.WORDS.format(book='DraftKings', url=URL)), URL)
        several = 'https://sportsbook.draftkings.com/?outcomes=0QA1%232_13L4Q1Q20+0HC87491404P550_1'
        self.assertEqual(slip_links.url_in(f'👉 [Open it in DraftKings](<{several}>) and check'), several)
        self.assertIsNone(slip_links.url_in('The facts only.'))
        self.assertIsNone(slip_links.url_in(None))

    def test_one_failed_read_gets_a_second_try(self):
        good, tries = feed([ROW]), []

        def flaky(*args, **params):
            tries.append(1)
            if len(tries) == 1:
                raise OSError('timed out')
            return good(*args, **params)
        self.assertEqual(link(flaky), URL)

    def test_a_broken_feed_never_stops_the_play(self):
        def broken(*_, **__):
            raise OSError('down')
        self.assertIsNone(link(broken))
        self.assertEqual(slip_links.twin(dict(PLAY, book='FanDuel'), fetch=broken, secret='k'), (None, None, None))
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
