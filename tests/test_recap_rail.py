"""The swipe version of the morning recap (owner, Dec 4): every result on the cover, three plays as slips."""
import json
import shutil
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import buffer_post as bp
import recap_rail
import receipts
import social_copy
import swipe_cards
import ticket_kit

NOW = datetime(2026, 12, 5, 6, 30, tzinfo=timezone.utc)
DUE = datetime(2026, 12, 5, 11, 45, tzinfo=timezone.utc)
KEY = 'receipt:day:2026-12-04'
CARD = 'receipt-day-2026-12-04-all-sports'


def nba_box(number, values, kickoff):
    """values: {athlete: points} for one Hawks game."""
    return {'eventId': f'NBA-{401909000 + number}', 'kickoff': kickoff, 'season': 2027, 'seasonType': 2, 'league': 'NBA',
            'teams': {'1': {'abbr': 'ATL', 'home': True, 'score': 110}, '2': {'abbr': 'BOS', 'home': False, 'score': 101}},
            'players': [{'id': a, 'name': a, 'team': '1', 'stats': {'min': 30, 'pts': v, 'reb': 4, 'ast': 3}} for a, v in values.items()]}


def nba_play(athlete, name, line, direction, result, odds=-110, **over):
    return {'id': f'NBA-{athlete}', 'league': 'NBA', 'marketType': 'player', 'player': name, 'athleteId': athlete, 'stat': 'pts',
            'direction': direction, 'line': line, 'odds': odds, 'book': 'DraftKings', 'riskUnits': 1, 'result': result,
            'kickoff': '2026-12-05T00:30Z', 'eventId': 'NBA-401909008', 'dailySelection': f'{name} {direction.upper()} {line:g} points',
            'dailyActual': 'Final: 9 points', 'posted': True,
            'game': {'teams': {'away': {'id': '2', 'name': 'Boston Celtics', 'abbreviation': 'BOS'},
                               'home': {'id': '1', 'name': 'Atlanta Hawks', 'abbreviation': 'ATL'}}}, **over}


class RailTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / 'data/sport-box').mkdir(parents=True)
        (self.root / 'data/boxscores').mkdir()
        shutil.copy(ROOT / 'data/team-colors-nba.json', self.root / 'data/team-colors-nba.json')
        boxes = [nba_box(n, {'11': 10 + n, '22': 20 - n, '33': 12, '44': 8}, f'2026-11-{10 + n}T00:30Z') for n in range(1, 8)]
        last = nba_box(8, {'11': 9, '22': 25, '33': 14, '44': 6}, '2026-12-05T00:30Z')
        later = nba_box(9, {'11': 40, '22': 40, '33': 40, '44': 40}, '2026-12-06T00:30Z')
        # The box score was corrected: only its last version counts, and only once.
        first_try = nba_box(8, {'11': 2, '22': 2, '33': 2, '44': 2}, '2026-12-05T00:30Z')
        (self.root / 'data/sport-box/nba-2027.jsonl').write_text(
            '\n'.join(json.dumps(b) for b in [*boxes, first_try, last, later]) + '\n', encoding='utf-8')
        self.rows = [nba_play('11', 'Dyson Daniels', 10.5, 'under', 'win'),
                     nba_play('22', 'Trae Young', 19.5, 'over', 'win', odds=130),
                     nba_play('33', 'Jalen Johnson', 18.5, 'over', 'loss'),
                     nba_play('44', 'Onyeka Okongwu', 9.5, 'over', 'loss', dailyChef=True, riskUnits=2)]
        self.receipt = {'key': KEY, 'card': CARD, 'text': 'Fri Dec 4 recap 🍳 2-2 on straights', 'railRows': self.rows,
                        'running': {'since': 'Nov 29', 'record': '21-11', 'units': 10.84}, 'pickIds': [r['id'] for r in self.rows],
                        'stale': NOW + timedelta(hours=20), 'due': DUE}

    def plan(self, **over):
        return recap_rail.plan(dict(self.receipt, **over), {}, self.root)

    def test_cover_lists_every_result_and_slips_put_the_chefs_pick_first(self):
        cards = self.plan()
        self.assertEqual([c['kind'] for c in cards], ['cover', 'slip', 'slip', 'slip'])
        cover = cards[0]['data']
        self.assertEqual([r['result'] for r in cover['rows']], ['win', 'win', 'loss', 'loss'])
        self.assertEqual((cover['record'], round(cover['net'], 2)), ('2-2', -0.79))
        self.assertEqual(cover['running'], 'Since Nov 29: 21-11 (+10.84u)')
        # A missed Chef's Pick leads the slips; then the wins, best price first. Nothing on the cover is hidden.
        self.assertEqual([c['data']['player'] for c in cards[1:]], ['Onyeka Okongwu', 'Trae Young', 'Dyson Daniels'])
        self.assertEqual([c['data']['place'] for c in cards[1:]], [[2, 4], [3, 4], [4, 4]])
        daniels = cards[3]['data']
        self.assertEqual([g['value'] for g in daniels['games']], [11, 12, 13, 14, 15, 16, 17, 9])
        self.assertEqual([g for g in daniels['games'] if g.get('final')], [{'value': 9, 'opp': 'BOS', 'final': True}])
        self.assertEqual((daniels['actual'], daniels['matchup']), (9, 'Celtics at Hawks'))

    def test_from_dec_20_every_straight_gets_its_slip(self):
        with mock.patch.object(swipe_cards, 'MANY_FROM', '2026-12-04'):
            cards = self.plan()
        self.assertEqual([c['data']['player'] for c in cards[1:]],
                         ['Onyeka Okongwu', 'Trae Young', 'Dyson Daniels', 'Jalen Johnson'])
        self.assertEqual([c['data']['place'] for c in cards[1:]], [[n, 5] for n in range(2, 6)])

    def test_every_image_passes_the_card_checks(self):
        with mock.patch.object(recap_rail, 'photo', return_value=None):
            for card in self.plan():
                svg = recap_rail.draw(card)
                self.assertIn('data-kookn-theme="ticket"', svg)
            slip = recap_rail.draw(self.plan()[1])
        self.assertIn('BURNT', slip)
        self.assertIn('CHEF’S PICK', slip)

    def test_new_grades_get_new_images_and_a_disagreeing_box_score_gets_no_slip(self):
        keys = [c['key'] for c in self.plan()]
        self.assertTrue(all(k.startswith('rail-2026-12-04-') for k in keys))
        self.assertEqual(keys, [c['key'] for c in self.plan()])
        self.rows[0]['result'] = 'loss'             # the stored box score says 9, which is under 10.5
        changed = self.plan()
        self.assertNotIn(keys[0], [c['key'] for c in changed])
        self.assertNotIn('Dyson Daniels', [c['data'].get('player') for c in changed])
        self.assertEqual(changed[0]['data']['record'], '1-3')

    def test_days_without_a_swipe_post(self):
        self.assertEqual(self.plan(key='receipt:day:2026-12-03'), [])          # already posted the old way
        self.assertEqual(self.plan(railRows=self.rows[:1]), [])                # one play needs no swipe
        self.assertEqual(self.plan(railRows=[dict(r, eventId='NBA-1') for r in self.rows]), [])
        self.assertEqual(recap_rail.plan({'key': 'receipt:week:2026-12-02'}, {}, self.root), [])

    def test_a_void_stays_on_the_cover_in_gray(self):
        self.rows[2].update(result='void', dailyActual='')
        cards = self.plan()
        self.assertEqual((cards[0]['data']['rows'][2]['result'], cards[0]['data']['rows'][2]['units']), ('void', 0))
        self.assertEqual(ticket_kit.qa(swipe_cards.cover(cards[0]['data']), 'cover'), [])
        self.assertIn('0.00u', swipe_cards.cover(cards[0]['data']).svg())

    def test_football_counts_a_game_without_a_catch(self):
        def box(n, kickoff, **stats):
            return {'eventId': f'4018{n}', 'kickoff': kickoff, 'league': 'NFL', 'season': 2026, 'seasonType': 2,
                    'away': {'id': '12', 'abbr': 'KC'}, 'home': {'id': '14', 'abbr': 'LAR'},
                    'players': [{'id': '9', 'name': 'A Back', 'team': '14', **stats}]}
        boxes = [box(1, '2026-11-01T18:00Z', rec=3, recYds=20, tgt=4), box(2, '2026-11-08T18:00Z', car=9, rushYds=40),
                 box(3, '2026-11-15T18:00Z', rec=2, recYds=9, tgt=2), box(4, '2026-12-05T01:15Z', rec=4, recYds=31, tgt=5)]
        (self.root / 'data/boxscores/nfl-2026.jsonl').write_text('\n'.join(map(json.dumps, boxes)) + '\n', encoding='utf-8')
        row = {'id': 'NFL-x', 'league': 'NFL', 'athleteId': '9', 'market': 'rec', 'gameIds': ['NFL-40184'], 'kickoff': '2026-12-05T01:15Z'}
        history, team = recap_rail.game_log(row, self.root)
        self.assertEqual(([g['value'] for g in history], team), ([3, 0, 2, 4], '14'))
        self.assertIsNone(recap_rail.game_log(dict(row, gameIds=['NFL-40185']), self.root))      # its box score is not in yet

    def test_missing_images_wait_then_fall_back_to_the_one_card(self):
        plan = mock.patch.object(recap_rail, 'plan', return_value=self.plan())
        art = mock.patch.multiple(bp, ticket_art_live=mock.Mock(return_value=True), plain_art_live=mock.Mock(return_value=True))
        with plan, art:
            urls, wait = recap_rail.images(self.receipt, {}, DUE, NOW, opener=lambda url: True, root=self.root)
            self.assertEqual((len(urls), wait), (4, False))
            self.assertTrue(urls[0].endswith('-1.png'))
            gone = lambda url: '-3.png' not in url
            self.assertEqual(recap_rail.images(self.receipt, {}, DUE, NOW, opener=gone, root=self.root), ([], True))
            self.assertEqual(recap_rail.images(self.receipt, {}, DUE, DUE - timedelta(minutes=30), opener=gone, root=self.root), ([], False))
        with mock.patch.object(recap_rail, 'plan', side_effect=ValueError('x')):
            self.assertEqual(recap_rail.images(self.receipt, {}, DUE, NOW, log=lambda *_: None, root=self.root), ([], False))

    def test_a_late_games_box_score_holds_the_swipes_until_shortly_before_the_post(self):
        store = self.root / 'data/sport-box/nba-2027.jsonl'
        full = store.read_text(encoding='utf-8')
        store.write_text('\n'.join(x for x in full.splitlines() if 'NBA-401909008' not in x) + '\n', encoding='utf-8')
        live = mock.patch.multiple(bp, ticket_art_live=mock.Mock(return_value=True), plain_art_live=mock.Mock(return_value=True))
        look = lambda now: recap_rail.images(self.receipt, {}, DUE, now, opener=lambda url: True, root=self.root)
        with live:
            self.assertEqual(len(recap_rail.awaiting_box(self.receipt, self.root)), 4)
            self.assertEqual(look(NOW), ([], True))
            self.assertEqual(look(DUE - timedelta(minutes=30)), ([], False))     # never late for a box score
            store.write_text(full, encoding='utf-8')
            self.assertEqual(recap_rail.awaiting_box(self.receipt, self.root), [])
            urls, wait = look(NOW)
            self.assertEqual((len(urls), wait), (4, False))
        voids = dict(self.receipt, railRows=[dict(r, result='void', eventId='NBA-1') for r in self.rows])
        self.assertEqual(recap_rail.awaiting_box(voids, self.root), [])

    def test_all_of_a_days_images_or_none(self):
        folder, drawn, said = self.root / 'cards', [], []

        def render(svg, path, size):
            self.assertEqual(size, (1080, swipe_cards.H))
            drawn.append(path.name)
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b'png')
        with mock.patch.object(recap_rail, 'photo', return_value=None), mock.patch.object(recap_rail.pick_card, 'render', render):
            out = recap_rail.render_due([self.receipt], {}, folder, NOW, root=self.root)
            self.assertEqual((len(out), len(drawn)), (4, 4))
            recap_rail.render_due([self.receipt], {}, folder, NOW, root=self.root)
            self.assertEqual(len(drawn), 4, 'images already drawn are left alone')
            self.assertEqual(recap_rail.render_due([dict(self.receipt, stale=NOW)], {}, folder, NOW, root=self.root), {})
            shutil.rmtree(folder)
            with mock.patch.object(swipe_cards, 'cover', side_effect=ValueError('too long')):
                self.assertEqual(recap_rail.render_due([self.receipt], {}, folder, NOW, said.append, self.root), {})
        self.assertFalse(folder.exists())
        self.assertIn('not drawn', said[0])


class PostTest(unittest.TestCase):
    URLS = [f'https://keenkooks.com/data/cards/rail-2026-12-04-abc-{n}.png' for n in range(1, 5)]

    def schedule(self, images, rows=None, refuse_many=False):
        calls = []

        def send(url, body, headers):
            made = body['variables']['input']
            calls.append(made)
            if refuse_many and len(made['assets']) > int(refuse_many):
                return 200, json.dumps({'data': {'createPost': {'message': 'Too many images'}}}).encode()
            return 200, json.dumps({'data': {'createPost': {'post': {'id': 'bp1', 'dueAt': made['dueAt'], 'text': 'x'}}}}).encode()
        text = 'Fri Dec 4 recap 🍳 2-1 on straights (+0.91u)\n✅ Trae Young OVER 19.5 points\n\nSince Nov 29: 21-10 (+11.54u)'
        rows = rows or [{'result': 'win', 'odds': 130, 'riskUnits': 1}, {'result': 'loss', 'odds': -110, 'riskUnits': 1}]
        ready = {'key': KEY, 'text': text, 'card': CARD, 'pickIds': ['a'], 'dailyRows': rows, 'railRows': rows}
        with mock.patch.object(bp.gates, 'Stores'), \
                mock.patch.object(receipts, 'ready', return_value=[ready]), mock.patch.object(recap_rail, 'images', return_value=images), \
                mock.patch.object(bp, 'ticket_art_live', return_value=True), mock.patch.object(bp, 'plain_art_live', return_value=True):
            posts = bp.schedule([(KEY, 'receipt', text, DUE, CARD)], 'ch-x', {'posts': []}, NOW, key='t', send=send,
                                opener=lambda _: True, log=lambda *_: None)['posts']
        return posts, calls

    def test_x_gets_the_swipe_images_and_discord_keeps_the_one_card(self):
        posts, calls = self.schedule((self.URLS, False))
        self.assertEqual([a['image']['url'] for a in calls[0]['assets']], self.URLS)
        self.assertEqual(posts[0]['swipeImages'], self.URLS)
        self.assertTrue(posts[0]['discord']['image'].endswith(f'{CARD}.png'))
        self.assertEqual(posts[0]['cardKey'], CARD)

    def test_waiting_refused_and_missing_images(self):
        self.assertEqual(self.schedule(([], True)), ([], []))
        posts, calls = self.schedule(([], False))
        self.assertEqual(len(calls[0]['assets']), 1)
        self.assertNotIn('swipeImages', posts[0])
        posts, calls = self.schedule((self.URLS, False), refuse_many=True)
        self.assertEqual([len(c['assets']) for c in calls], [4, 1])
        self.assertNotIn('swipeImages', posts[0])

    def test_only_a_winning_day_asks_for_the_follow_and_only_on_x(self):
        posts, calls = self.schedule((self.URLS, False))
        self.assertIn('\nSince Nov 29: 21-10 (+11.54u)\nFollow for today’s card 🍳\n\n21+ only', calls[0]['text'])
        self.assertNotIn('Follow', posts[0]['discord']['text'])
        self.assertIn('Since Nov 29', posts[0]['discord']['text'])
        _, calls = self.schedule((self.URLS, False), rows=[{'result': 'loss', 'odds': -110, 'riskUnits': 1}] * 2)
        self.assertNotIn('Follow', calls[0]['text'])
        self.assertEqual(social_copy.without_playbook('Plain words'), 'Plain words')

    def test_more_than_four_go_out_together_or_as_the_first_four(self):
        six = self.URLS + [u.replace('rail', 'more') for u in self.URLS[:2]]
        posts, calls = self.schedule((six, False))
        self.assertEqual((len(calls), len(calls[0]['assets']), posts[0]['swipeImages']), (1, 6, six))
        posts, calls = self.schedule((six, False), refuse_many=4)
        self.assertEqual([len(c['assets']) for c in calls], [6, 4])
        self.assertEqual(posts[0]['swipeImages'], six[:4])
        self.assertNotIn('replyImages', posts[0])
        _, calls = self.schedule((six, False), refuse_many=True)
        self.assertEqual([len(c['assets']) for c in calls], [6, 4, 1])

    def test_more_than_x_allows_never_reach_buffer(self):
        with self.assertRaises(bp.BufferError):
            bp.create_post('Recap', 'ch-x', DUE, self.URLS * 5 + self.URLS[:1], key='t', send=mock.Mock(side_effect=AssertionError))


if __name__ == '__main__':
    unittest.main()
