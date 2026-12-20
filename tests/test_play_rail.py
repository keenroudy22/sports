"""Today's plays as a swipe post with real reasons (owner, Dec 4)."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import buffer_post
import play_case
import play_rail
import recap_rail
import swipe_cards
import receipts
import ticket_kit
import todays_menu
import tonights_card
import x_post

NOW = datetime(2026, 12, 8, 18, 0, tzinfo=timezone.utc)          # 1:00 PM Eastern
KICK = datetime(2026, 12, 9, 0, 0, tzinfo=timezone.utc)          # 7:00 PM
SOURCE = 'https://www.espn.com/nba/game/_/gameId/1'
REASONS = [{'text': 'Miami is out two guards, so he runs the second unit by himself.', 'source': SOURCE},
           {'text': 'Utah gives up the most assists in the league to point guards.', 'source': SOURCE}]
TEAMS = {'away': {'id': '14', 'abbreviation': 'MIA', 'name': 'Miami Heat'},
         'home': {'id': '26', 'abbreviation': 'UTAH', 'name': 'Utah Jazz'}}


def play(number, name='Cam Spencer', hours=0, **extra):
    begins = (KICK + timedelta(hours=hours)).strftime('%Y-%m-%dT%H:%M:%SZ')
    return {'id': f'NBA-reviewed-{number}', 'league': 'NBA', 'marketType': 'player', 'player': name, 'athleteId': str(number),
            'direction': 'over', 'line': 4.5, 'stat': 'ast', 'book': 'DraftKings', 'odds': -110, 'riskUnits': 1,
            'eventId': f'NBA-9{number}', 'kickoff': begins, 'game': {'teams': TEAMS}, 'posted': True,
            'dailySelection': f'{name} OVER 4.5 assists', **extra}


def spec(*rows, reasons=None, **extra):
    return {'slips': [{'play': row['id'], 'reasons': reasons or REASONS} for row in rows], **extra}


class Rail(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.addCleanup(self.folder.cleanup)
        (self.root / 'data/sport-box').mkdir(parents=True)
        (self.root / 'data/team-colors-nba.json').write_text(json.dumps({'teams': {
            '14': {'short': 'Heat', 'color': '98002e', 'alternateColor': '000000'},
            '26': {'short': 'Jazz', 'color': '3e2680', 'alternateColor': 'ffffff'}}}))
        rows = []
        for n in range(6):
            rows.append({'eventId': f'NBA-1{n}', 'league': 'NBA', 'season': 2027, 'seasonType': 2,
                         'kickoff': f'2026-11-{10 + n}T00:00Z', 'retrievedAt': f'2026-11-{10 + n}T06:00:00Z',
                         'teams': {'14': {'abbr': 'MIA'}, '5': {'abbr': 'CLE'}},
                         'players': [{'id': str(i), 'team': '14', 'stats': {'min': 30, 'ast': 3 + n}} for i in range(1, 7)]})
        (self.root / 'data/sport-box/nba-2027.jsonl').write_text('\n'.join(map(json.dumps, rows)) + '\n')
        self.plays = [play(1), play(2, 'Ace Bailey', 1, dailyChef=True), play(3, 'Jalen Green', 2)]

    def rows(self, *plays):
        return [(datetime.fromisoformat(p['kickoff'].replace('Z', '+00:00')), p) for p in plays or self.plays]

    def build(self, wanted, now=NOW, rows=None):
        return play_rail.build(wanted, rows or self.rows(), {}, now, self.root)

    def test_the_chefs_pick_leads_and_each_slip_has_his_games_and_our_reasons(self):
        rail, held = self.build(spec(*self.plays))
        self.assertIsNone(held)
        self.assertEqual([c['data']['player'] for c in rail['cards']], ['Ace Bailey', 'Cam Spencer', 'Jalen Green'])
        first = rail['cards'][0]['data']
        self.assertEqual((first['place'], first['when'], first['odds'], first['bet']), ([1, 3], 'TUE, DEC 8', -110, 'over 4.5 assists'))
        self.assertEqual([g['value'] for g in first['games']], [3, 4, 5, 6, 7, 8])
        self.assertFalse(any(g.get('final') for g in first['games']))
        self.assertEqual(first['reasons'], [r['text'] for r in REASONS])
        self.assertNotIn('result', first)
        self.assertEqual([c['data']['starts'] for c in rail['cards']], ['8 PM', '7 PM', '9 PM'])
        self.assertEqual(rail['due'], '2026-12-08T22:45:00Z')                       # 5:45 PM
        self.assertEqual(self.build(spec(*self.plays, post_at='15:10'))[0]['due'], '2026-12-08T20:10:00Z')
        self.assertTrue(all(c['key'].startswith('plays-2026-12-08-') for c in rail['cards']))
        with mock.patch.object(recap_rail, 'photo', return_value=None):
            for card in rail['cards']:
                self.assertIn('<svg', recap_rail.draw(card))

    def test_a_streak_is_not_a_reason(self):
        streaks = [{'text': t, 'source': SOURCE} for t in ('He has gone over 4.5 in 8 of his last 10.', 'He has 5 or more in each of his last four.')]
        self.assertIn('the chart on the slip already shows those', self.build(spec(*self.plays, reasons=streaks))[1])
        thin = [REASONS[0], {'text': 'DraftKings has the best price on it right now.', 'source': SOURCE}]
        self.assertIn('at least two', self.build(spec(*self.plays, reasons=thin))[1])
        self.assertIn('two or three reasons', self.build(spec(*self.plays, reasons=REASONS[:1]))[1])
        self.assertIn('https page', self.build(spec(*self.plays, reasons=[REASONS[0], {'text': REASONS[1]['text']}]))[1])
        self.assertIn('says the same thing twice', self.build(spec(*self.plays, reasons=[REASONS[0], REASONS[0]]))[1])
        self.assertIn('characters', self.build(spec(*self.plays, reasons=[REASONS[0], {'text': 'Out. ' * 40, 'source': SOURCE}]))[1])

    def test_only_todays_posted_plays_with_time_for_the_website_to_draw(self):
        self.assertIn('Not a posted straight', self.build(spec(self.plays[0], play(9)))[1])
        self.assertIn('Each play goes on one slip', self.build(spec(self.plays[0], self.plays[0]))[1])
        self.assertIn('Pick 2 to 5', self.build(spec(self.plays[0]))[1])
        self.assertIn('needs about 40 minutes', self.build(spec(*self.plays, post_at='13:20'))[1])
        self.assertIn('starts too soon', self.build(spec(*self.plays, post_at='18:50'))[1])
        self.assertIn('Eastern time', self.build(spec(*self.plays, post_at='noon'))[1])
        self.assertIn('no chart', self.build(spec(self.plays[0], play(7)), rows=self.rows(self.plays[0], play(7)))[1])

    def test_a_five_play_day_puts_the_fifth_slip_in_our_reply(self):
        five = self.plays + [play(4, 'Kel Jones', 3), play(5, 'Bo Hart', 4)]
        rail, held = self.build(spec(*five), rows=self.rows(*five))
        self.assertIsNone(held)
        self.assertEqual([c['data']['place'] for c in rail['cards']], [[n, 5] for n in range(1, 6)])
        with mock.patch.object(recap_rail, 'photo', return_value=None):
            badges = [recap_rail.draw(card) for card in rail['cards']]
        self.assertIn('ONE MORE BELOW', badges[3])
        self.assertIn('SWIPE', badges[2])
        self.assertNotIn('SWIPE', badges[4] + badges[3])
        six = five + [play(6, 'Al Moe', 5)]
        self.assertIn('Pick 2 to 5', self.build(spec(*six), rows=self.rows(*six))[1])

        urls = [f'https://keenkooks.com/data/cards/plays-2026-12-08-abc-{n}.png' for n in range(1, 6)]
        text = f"Tonight's card 🍳\n\nCam Spencer over 4.5 assists\n\n{tonights_card.SWIPE}\n\n21+ only"
        due = datetime(2026, 12, 8, 22, 45, tzinfo=timezone.utc)

        def schedule(refuse_thread=False, day='2026-12-08', most=99):
            due = datetime.fromisoformat(f'{day}T22:45:00+00:00')
            calls = []

            def send(url, body, headers):
                made = json.loads(json.dumps(body['variables']['input']))    # Buffer's copy, before any retry changes it
                calls.append(made)
                if len(made['assets']) > most:
                    return 200, json.dumps({'data': {'createPost': {'message': 'Too many images'}}}).encode()
                if refuse_thread and 'metadata' in made:
                    return 200, json.dumps({'data': {'createPost': {'message': 'Threads are not available'}}}).encode()
                return 200, json.dumps({'data': {'createPost': {'post': {'id': 'bp1', 'dueAt': made['dueAt'], 'text': 'x'}}}}).encode()
            with mock.patch.object(buffer_post.gates, 'Stores'), mock.patch.object(play_rail, 'attach', return_value=(urls, False)):
                posts = buffer_post.schedule([(f'tonight:{day}', 'menu', text, due, None)], 'ch-x', {'posts': []},
                                             due - timedelta(minutes=20), key='t', send=send, opener=lambda _: True,
                                             log=lambda *_: None)['posts']
            return posts, calls
        posts, calls = schedule()
        self.assertEqual([a['image']['url'] for a in calls[0]['assets']], urls[:4])
        first, second = calls[0]['metadata']['twitter']['thread']
        self.assertEqual(first['assets'], calls[0]['assets'])
        self.assertEqual(second, {'text': play_rail.REPLY, 'assets': [{'image': {'url': urls[4]}}]})
        self.assertEqual((posts[0]['swipeImages'], posts[0]['replyImages']), (urls[:4], urls[4:]))
        posts, calls = schedule(refuse_thread=True)                 # the four still go out
        self.assertEqual([('metadata' in c, len(c['assets'])) for c in calls], [(True, 4), (False, 4)])
        self.assertEqual(posts[0]['swipeImages'], urls[:4])
        posts, calls = schedule(day='2026-12-20')                   # every slip on the post
        self.assertEqual((len(calls), len(calls[0]['assets'])), (1, 5))
        self.assertNotIn('metadata', calls[0])
        self.assertEqual(posts[0]['swipeImages'], urls)
        posts, calls = schedule(day='2026-12-20', most=4)           # refused: four, and the fifth in our reply
        self.assertEqual([len(c['assets']) for c in calls], [5, 4])
        self.assertEqual((posts[0]['swipeImages'], posts[0]['replyImages']), (urls[:4], urls[4:]))
        self.assertEqual([swipe_cards.onward(4, 5, '2026-12-20T16:00:00Z'), swipe_cards.onward(5, 5, '2026-12-20')], ['  ›  SWIPE', ''])

    def save(self, **extra):
        rail, held = self.build(spec(*self.plays, **extra))
        self.assertIsNone(held)
        target = play_rail.path(rail['day'], self.root)
        target.parent.mkdir(parents=True)
        target.write_text(json.dumps(rail))
        return rail

    def post(self, rows, now, root=None):
        log = {'posts': [{'id': row['id'], 'kind': 'buffer:nba-trial', 'nbaPick': True, 'sentAt': '2026-12-08T14:30:00Z'} for row in rows]}
        real = play_rail.saved
        with mock.patch.object(receipts, 'nba_daily_rows', return_value=rows), \
                mock.patch.object(receipts, 'cbb_daily_rows', return_value=[]), \
                mock.patch.object(receipts, 'released_first', return_value={}), \
                mock.patch.object(play_rail, 'saved', side_effect=lambda day, _=None: real(day, self.root)), \
                mock.patch.object(todays_menu, 'running', return_value={'since': 'Nov 29', 'record': '19-9', 'units': 10.63}):
            return tonights_card.post({}, {}, {}, log, now)

    def test_the_days_card_goes_at_the_rails_time_and_asks_for_the_swipe(self):
        self.assertIsNone(self.post(self.plays, NOW))                              # no rail: evening only
        self.save(post_at='15:10')
        self.assertIsNone(self.post(self.plays, NOW))
        post = self.post(self.plays, datetime(2026, 12, 8, 19, 50, tzinfo=timezone.utc))
        self.assertTrue(post['text'].startswith("Today's card 🍳 Tue Dec 8"))
        self.assertIn('Swipe for why I like them 👉', post['text'])
        self.assertEqual(post['due'], datetime(2026, 12, 8, 20, 10, tzinfo=timezone.utc))
        self.assertLessEqual(x_post.tweet_length(post['text']), x_post.LIMIT)
        self.assertEqual(receipts.guard(post), [])
        pulled = [dict(self.plays[0], entryNote='out'), *self.plays[1:]]
        self.assertNotIn('Swipe', self.post(pulled, datetime(2026, 12, 8, 19, 50, tzinfo=timezone.utc))['text'])

    def test_pictures_are_all_up_or_the_card_goes_as_words(self):
        self.save()
        due = datetime(2026, 12, 8, 22, 45, tzinfo=timezone.utc)
        text = f"Tonight's card 🍳\n\nCam Spencer over 4.5 assists\n\n{tonights_card.SWIPE}\n\n21+ only"
        live = {'return_value': 'https://keenkooks.com/data/cards/x.png'}
        with mock.patch.object(buffer_post, 'ticket_art_live', return_value=True), \
                mock.patch.object(buffer_post, 'plain_art_live', return_value=True), \
                mock.patch.object(buffer_post, 'live_card_url', **live) as card:
            attach = lambda words, at: play_rail.attach('tonight:2026-12-08', words, due, at, log=lambda *_: None, root=self.root)
            self.assertEqual(len(attach(text, due - timedelta(minutes=20))[0]), 3)
            self.assertEqual(attach(text.replace(tonights_card.SWIPE, ''), due), ([], False))
            self.assertTrue(play_rail.ready(due - timedelta(minutes=20), {'posts': []}, root=self.root))
            self.assertFalse(play_rail.ready(due - timedelta(minutes=40), {'posts': []}, root=self.root))
            self.assertFalse(play_rail.ready(due, {'posts': [{'id': 'tonight:2026-12-08'}]}, root=self.root))
            card.side_effect = ['https://keenkooks.com/1.png', None, None] * 5
            self.assertEqual(attach(text, due - timedelta(minutes=20)), ([], True))
            self.assertEqual(attach(text, due - timedelta(minutes=5)), ([], False))
            self.assertFalse(play_rail.ready(due - timedelta(minutes=20), {'posts': []}, root=self.root))
            self.assertTrue(play_rail.ready(due - timedelta(minutes=5), {'posts': []}, root=self.root))
        self.assertNotIn('Swipe', play_rail.without_swipe(text))
        self.assertTrue(play_rail.without_swipe(text).endswith('assists\n\n21+ only'))
        self.assertEqual(play_rail.attach('tonight:2026-12-09', text, due, due, root=self.root), ([], False))

    def test_the_website_draws_them_until_the_post_is_out(self):
        rail = self.save()
        out = self.root / 'cards'
        with mock.patch.object(recap_rail, 'photo', return_value=None), \
                mock.patch('pick_card.render', side_effect=lambda svg, path, size: path.write_bytes(b'png')) as render:
            self.assertEqual(set(play_rail.render_due(out, {'posts': []}, NOW, root=self.root)), {c['key'] for c in rail['cards']})
            play_rail.render_due(out, {'posts': []}, NOW, root=self.root)
            self.assertEqual(render.call_count, 3)
            self.assertEqual(play_rail.render_due(out, {'posts': [{'id': 'tonight:2026-12-08', 'sentAt': 'x'}]}, NOW, root=self.root), {})


class RealReasons(unittest.TestCase):
    def test_counts_and_prices_alone_are_not_reasons(self):
        for text in ("I'm taking Castle's passing: 9, 9 and 8 assists on 36, 31 and 36 minutes.", 'Only 7 of 21 season games finished above 10.5 points.',
                     'FanDuel 57.5 is 2 yards lower than DraftKings 59.5.', '7 out of 10 games over.'):
            self.assertFalse(play_case.real(text), text)
        for text in ('Nine shots a game since Castle came back, down from 14.', 'He had 6 catches against this defense last week.',
                     'Tech has given up 91 or more to a back in 3 of its last 4.', 'He gets 34% of the targets.'):
            self.assertTrue(play_case.real(text), text)


if __name__ == '__main__':
    unittest.main()
