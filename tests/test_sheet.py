import sys
import unittest
import tempfile
from unittest.mock import patch
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import sheet


def card(gid, kickoff, gap=0.0, league='NFL', week=3, **over):
    base = {'id': gid, 'league': league, 'kickoff': kickoff, 'state': 'pre', 'fcs': False, 'week': week,
            'away': {'abbr': f'A{gid}', 'id': '1', 'color': '#002244', 'alt': '#b0b7bc'},
            'home': {'abbr': f'H{gid}', 'id': '2', 'color': '#ffb612', 'alt': '#000000'},
            'v2': {'away': 20.4, 'home': 24.0, 'margin': 3.6, 'total': 44.4, 'winProb': 0.62, 'sparse': False},
            'market': {'spread': -2.5, 'total': 41.5},
            'value': {'spread': {'side': 'home', 'line': -2.5, 'odds': -105, 'book': 'FanDuel',
                                 'chance': .58, 'needs': .512, 'edge': 6.8, 'tier': 'strong', 'thin': False},
                      'total': {'side': 'over', 'line': 41.5, 'odds': -110, 'book': 'BetMGM',
                                'chance': .52, 'needs': .524, 'edge': -.4, 'tier': 'pass', 'thin': False}},
            'lean': {'side': 'home', 'spread': gap, 'spreadChance': 0.58, 'total': 2.9, 'totalChance': 0.52}}
    base.update(over)
    for value in (base.get('value') or {}).values():
        value.setdefault('observedAt', '2026-09-27T13:00:00Z')
    return base


SUNDAY = date(2026, 9, 27)
RENDERED_AT = datetime(2026, 9, 27, 14, tzinfo=timezone.utc)


class PickTests(unittest.TestCase):
    def test_public_rebrand_never_falls_back_to_thesc(self):
        self.assertEqual(sheet.book_short('theScore Bet'), 'ESPN')

    def test_the_nfl_sheet_is_the_strongest_sunday_games_in_kickoff_order(self):
        cards = [card('late', '2026-09-27T20:25Z', gap=4), card('early', '2026-09-27T17:00Z', gap=5), card('mon', '2026-09-29T00:15Z'),
                 card('nov2', '2026-09-27T17:00Z', v2=None), card('started', '2026-09-27T17:00Z', state='in')]
        self.assertEqual([c['id'] for c in sheet.pick_games(cards, 'NFL', SUNDAY)], ['early', 'late'])

    def test_college_takes_the_biggest_gaps_and_no_fcs_game(self):
        cards = [card(f'g{i}', '2026-09-26T16:00Z', gap=float(i), league='CFB') for i in range(20)]
        cards.append(card('fcs', '2026-09-26T16:00Z', gap=40.0, league='CFB', fcs=True))
        picked = sheet.pick_games(cards, 'CFB', date(2026, 9, 26))
        self.assertEqual(len(picked), sheet.MOST)
        self.assertNotIn('fcs', [c['id'] for c in picked])
        self.assertNotIn('g0', [c['id'] for c in picked], 'the smallest gaps are left off')


class DrawTests(unittest.TestCase):
    def test_the_sheet_says_save_this_and_shows_every_number_the_games_page_does(self):
        games = [card('a', '2026-09-27T17:00Z', gap=2.4), card('b', '2026-09-27T20:25Z')]
        text = sheet.svg(games, 'NFL', SUNDAY, 3, {('a', 'away'): 'data:image/png;base64,x'}, RENDERED_AT)
        for needle in ('SAVE THIS', 'WEEK 3 NFL PROJECTIONS', 'Sunday, September 27', 'numbered rings name the lines we like', 'Aa', 'Ha',
                       '≈20', '≈24', '62%', '38%', 'OUR NUMBER / MARKET', 'Ha -4', 'LIKE: Ha -2.5 -105 FD', '≈44', 'OVER 41.5 -110 MGM',
                       'Left: model · Right: market', 'data:image/png;base64,x', 'Green names the line we like.'):
            self.assertIn(needle, text, needle)
        self.assertIn(sheet.ACCENT + '" font-size="23" font-weight="800" text-anchor="end">LIKE: Ha -2.5 -105 FD', text,
                      'the actual line and price we like are mint, not merely our projected spread')
        self.assertIn('Green names the line we like.', text)
        self.assertIn('stroke="' + sheet.ACCENT + '" stroke-width="4"', text, 'watch games get a mint ring')

    def test_a_full_slate_uses_compact_tiles_and_numbers_the_six_favorite_priced_projections(self):
        games = [card(str(i), f'2026-09-27T{17 + i // 6:02d}:00Z', gap=float(i),
                      value={'spread': {'side': 'home', 'line': -2.5, 'odds': -105, 'book': 'FanDuel',
                                        'chance': .55 + i / 100, 'needs': .512, 'edge': float(i),
                                        'tier': 'lean' if i else 'pass', 'thin': False}}) for i in range(16)]
        text = sheet.svg(games, 'NFL', SUNDAY, 3, now=RENDERED_AT)
        self.assertEqual(text.count('stroke="' + sheet.ACCENT + '" stroke-width="4"'), 6)
        for rank in ('>1</text>', '>2</text>', '>3</text>', '>4</text>', '>5</text>', '>6</text>'):
            self.assertIn(rank, text)
        self.assertIn('LIKE: H15 -2.5 -105 FD', text)
        self.assertNotIn('OUR NUMBER / MARKET', text, 'compact tiles keep the comparison on one line')

    def test_the_watch_badge_names_the_market_with_value_after_price(self):
        total = card('total', '2026-09-27T17:00Z', gap=20.0,
                     value={'total': {'side': 'under', 'line': 44.5, 'odds': 100, 'book': 'BetMGM',
                                      'chance': .56, 'needs': .5, 'edge': 6.0, 'tier': 'strong', 'thin': False}})
        spread = card('spread', '2026-09-27T20:25Z', gap=7.0)
        text = sheet.svg([total, spread], 'NFL', SUNDAY, 3, now=RENDERED_AT)
        self.assertIn('LIKE: UNDER 44.5 +100 MGM', text)
        self.assertIn('LIKE: Hspread -2.5 -105 FD', text)
        self.assertEqual(sheet.priced_watch(total)[1:3], ('total', 'UNDER 44.5'))

    def test_an_unpriced_gap_is_not_highlighted_but_a_strong_performance_caution_can_be(self):
        unpriced = card('gap', '2026-09-27T17:00Z', gap=30, value=None)
        paused = card('paused', '2026-09-27T20:25Z', gap=30,
                      value={'total': {'side': 'over', 'line': 41.5, 'odds': -105, 'book': 'FanDuel',
                                       'chance': .60, 'needs': .512, 'edge': 8.8, 'tier': 'strong',
                                       'paused': True, 'thin': False}})
        text = sheet.svg([unpriced, paused], 'NFL', SUNDAY, 3, now=RENDERED_AT)
        self.assertEqual(text.count('stroke="' + sheet.ACCENT + '" stroke-width="4"'), 1)
        self.assertIn('LIKE: OVER 41.5 -105 FD', text)

    def test_a_stale_price_never_gets_a_ring_and_a_large_college_gap_is_labeled(self):
        stale = card('stale', '2026-09-27T17:00Z', gap=8, league='CFB')
        stale['value']['spread']['observedAt'] = '2026-09-27T08:00:00Z'
        self.assertEqual(sheet.watches([stale], RENDERED_AT), {})
        fresh = card('fresh', '2026-09-27T17:00Z', gap=11.1, league='CFB')
        watched = sheet.watches([fresh], RENDERED_AT)['fresh']
        self.assertEqual(watched[3]['collegeGapCaution'], 11.1)
        text = sheet.svg([fresh], 'CFB', SUNDAY, 3, now=RENDERED_AT)
        self.assertIn('College gap 11.1 pts · use caution', text)

    def test_a_dark_team_colour_gives_way_to_one_that_shows(self):
        self.assertEqual(sheet.readable({'color': '#5a1414', 'alt': '#ffb612'}), '#ffb612')
        self.assertEqual(sheet.readable({'color': '#d50a0a', 'alt': '#34302b'}), '#d50a0a')
        light = sheet.readable({'color': '#241773', 'alt': '#ffffff'})
        self.assertNotIn(light, ('#241773', '#ffffff'), 'lightened, never plain white')
        self.assertEqual(sheet.readable({}), sheet.ACCENT)


class PostTests(unittest.TestCase):
    GAMES = {f'g{i}': {'id': f'g{i}', 'league': 'NFL', 'week': 3, 'kickoff': '2026-09-27T17:00Z'} for i in range(5)}

    def test_the_sheet_posts_at_eight_on_its_day_with_the_ask_first(self):
        early = datetime(2026, 9, 27, 10, 45, tzinfo=timezone.utc)       # 6:45 AM ET Sunday
        one_watch = [card('watch', '2026-09-27T17:00Z')]
        one_watch[0]['value']['spread']['observedAt']='2026-09-27T10:30:00Z'
        post = sheet.post(self.GAMES, early, cards=one_watch)
        self.assertEqual((post['key'], post['kind'], post['card']), ('sheet:NFL:2026-09-27', 'sheet', 'sheet-nfl-2026-09-27'))
        self.assertEqual(post['text'], '📌 Full NFL projections for the slate.\n'
                                       'My scores next to the book. The outlined matchup contains the line I’m watching.\n📌 Save this one\n#NFL')
        self.assertEqual(post['due'], datetime(2026, 9, 27, 12, 0, tzinfo=timezone.utc))
        import receipts
        self.assertEqual(receipts.guard(post), [])
        self.assertIsNone(sheet.post(self.GAMES, datetime(2026, 9, 27, 16, 0, tzinfo=timezone.utc), cards=one_watch), 'past 11:45 AM it is too late')
        monday_games = {'mnf': {'id': 'mnf', 'league': 'NFL', 'week': 4,
                                'kickoff': '2026-09-29T00:15:00Z'}}
        monday_card = card('mnf', '2026-09-29T00:15:00Z')
        monday_card['value']['spread']['observedAt']='2026-09-28T11:30:00Z'
        monday = sheet.post(monday_games, datetime(2026, 9, 28, 12, 0, tzinfo=timezone.utc), cards=[monday_card])
        self.assertEqual(monday['text'], "📌 Tonight's MNF projection.\n"
                         'My number next to Vegas, plus the line I like most.\n📌 Save this one\n#NFL')
        thursday_games = {'tnf': {'id': 'tnf', 'league': 'NFL', 'week': 4,
                                  'kickoff': '2026-10-02T00:15:00Z'}}
        thursday_card = card('tnf', '2026-10-02T00:15:00Z')
        thursday_card['value']['spread']['observedAt']='2026-10-01T11:30:00Z'
        thursday = sheet.post(thursday_games, datetime(2026, 10, 1, 12, 0, tzinfo=timezone.utc), cards=[thursday_card])
        self.assertIsNotNone(thursday)
        self.assertIn("Tonight's TNF projection", thursday['text'])
        few = dict(list(self.GAMES.items())[:3])
        self.assertIsNone(sheet.post(few, early, cards=one_watch), 'a thin slate gets no sheet')

    def test_projection_caption_matches_zero_one_or_many_actual_outlines(self):
        early = datetime(2026, 9, 27, 10, 45, tzinfo=timezone.utc)
        none = card('none', '2026-09-27T17:00Z', value=None)
        one = card('one', '2026-09-27T17:00Z')
        two = card('two', '2026-09-27T20:25Z')
        for watched in (one,two): watched['value']['spread']['observedAt']='2026-09-27T10:30:00Z'
        self.assertIn('My score for every game, next to the book.', sheet.post(self.GAMES, early, cards=[none])['text'])
        self.assertNotIn('watch check', sheet.post(self.GAMES, early, cards=[none])['text'])
        self.assertIn('The outlined matchup', sheet.post(self.GAMES, early, cards=[one])['text'])
        self.assertIn('Numbered outlines mark the lines', sheet.post(self.GAMES, early, cards=[one,two])['text'])

    def test_the_next_slate_sheet_posts_the_night_before(self):
        saturday_evening = datetime(2026, 9, 27, 0, 0, tzinfo=timezone.utc)  # Sat 8 PM ET
        post = sheet.post(self.GAMES, saturday_evening)
        self.assertEqual(post['key'], 'sheet:NFL:2026-09-27')
        self.assertEqual(post['due'], saturday_evening + timedelta(minutes=2))
        self.assertIn("Tomorrow's NFL projections", post['text'])

    def test_monday_and_thursday_single_games_render_but_weekend_stays_full_slate(self):
        monday = date(2026, 9, 28)
        monday_card = card('mnf', '2026-09-29T00:15:00Z')
        due = sheet.due(datetime(2026, 9, 28, 12, 0, tzinfo=timezone.utc), [monday_card])
        self.assertEqual([(league, day, len(games)) for league, day, games in due], [('NFL', monday, 1)])
        sparse_sunday = [card(f'g{i}', '2026-09-27T17:00:00Z') for i in range(3)]
        self.assertEqual(sheet.due(datetime(2026, 9, 27, 12, 0, tzinfo=timezone.utc), sparse_sunday), [])

    def test_tnf_title_and_preview_caption_do_not_claim_a_full_week(self):
        day=date(2026,10,22)
        game=card('tnf','2026-10-23T00:15:00Z',week=7)
        text=sheet.svg([game],'NFL',day,7,now=RENDERED_AT)
        self.assertIn('TNF PROJECTIONS',text)
        self.assertNotIn('WEEK 7 NFL PROJECTIONS',text)
        self.assertIn('data-layout="single-matchup"',text)
        with patch.object(sheet.pick_card,'felt_enabled',return_value=True):
            felt=sheet.svg([game],'NFL',day,7,now=RENDERED_AT)
        self.assertIn('TNF PROJECTIONS',felt)
        self.assertNotIn('WEEK 7 NFL PROJECTIONS',felt)
        self.assertIn('width="952"',felt)
        post=sheet.post({'tnf':game},datetime(2026,10,21,23,tzinfo=timezone.utc))
        self.assertIn("Tomorrow night's TNF projection",post['text'])
        self.assertEqual(sheet.title_for([game,card('sun','2026-10-25T17:00Z')],'NFL',day,7),'WEEK 7 NFL PROJECTIONS')

    def test_a_sent_sheet_is_preserved_not_redrawn_under_new_label(self):
        day=date(2026,10,22);now=datetime(2026,10,22,11,tzinfo=timezone.utc)
        game=card('tnf','2026-10-23T00:15:00Z',week=7)
        with tempfile.TemporaryDirectory() as folder, patch.object(sheet.pick_card,'render',side_effect=AssertionError('never redraw sent art')):
            path=Path(folder)/f'{sheet.key("NFL",day)}.png';path.write_bytes(b'original posted pixels')
            result=sheet.render_due(now,folder,cards=[game],posted_keys={sheet.key('NFL',day)},fetch=lambda *_:None)
            self.assertEqual(path.read_bytes(),b'original posted pixels')
            self.assertEqual(result[sheet.key('NFL',day)],path)


if __name__ == '__main__':
    unittest.main()
