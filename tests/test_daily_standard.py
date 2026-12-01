"""The owner's daily standard (Nov 30): Daily Double, daily parlay, weekend lotto, exposure and checklist."""
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import daily_checklist
import gates
import staking
import stored_ticket as t

SATURDAY = datetime(2026, 12, 5, 16, 0, tzinfo=timezone.utc)      # 11 AM Eastern
MONDAY = datetime(2026, 12, 7, 16, 0, tzinfo=timezone.utc)


def stamp(value):
    return value.strftime('%Y-%m-%dT%H:%M:%SZ')


def football(now, count, league='CFB'):
    """count games, each with one player who has a 2+ receptions alternate at -300."""
    kick = stamp(now + timedelta(hours=3))
    games, names, odds = {}, {}, {}
    for i in range(1, count + 1):
        key = f'{league}-{i}'
        games[key] = {'id': key, 'league': league, 'state': 'pre', 'kickoff': kick, 'season': 2026, 'week': 14}
        names[str(i)] = f'Player {i}'
        odds[key] = {'retrievedAt': stamp(now - timedelta(minutes=30)),
                     'books': {'draftkings': {'markets': {'rec': {f'Player {i}': {
                         'line': 4.5, 'over': -110, 'under': -110,
                         'alternates': [{'line': 1.5, 'over': -300}, {'line': 2.5, 'over': 120}]}}}}}}
    ctx = SimpleNamespace(now=now, games=games, names=names, prop_odds=odds, first={}, latest={})
    return ctx


REASON = 'He has cleared this number in every game in his current role this season.'


def spec(count, line=1.5):
    return {'book': 'DraftKings', 'why': 'Steady roles at low numbers across the slate today.',
            'risk': 'One quiet game from any player ends the ticket.',
            'legs': [{'gameId': f'CFB-{i}', 'athleteId': str(i), 'market': 'rec', 'line': line,
                      'direction': 'over', 'reason': REASON} for i in range(1, count + 1)]}


def build(s, ctx, now, style):
    with mock.patch.object(gates, 'admit', return_value=(True, [])):
        return t.build(s, ctx, now, style)


class DailyDouble(unittest.TestCase):
    def test_two_favorites_near_even_money(self):
        ctx = football(MONDAY, 2)
        pick, held = build(spec(2), ctx, MONDAY, 'daily-double')
        self.assertIsNone(held)
        self.assertEqual(pick['odds'], t.combined([-300, -300]))          # -129
        self.assertEqual((pick['parlayStyle'], pick['riskUnits'], pick['parlayType']), ('daily-double', .25, 'longshot'))
        self.assertIn('-dd-', pick['id'])
        self.assertEqual(pick['title'], 'Daily Double at DraftKings')
        self.assertTrue(gates.longshot_shape(pick, ctx).ok)

    def test_a_long_price_is_not_a_daily_double(self):
        ctx = football(MONDAY, 2)
        pick, held = build(spec(2, line=2.5), ctx, MONDAY, 'daily-double')   # +120 x +120
        self.assertIsNone(pick)
        self.assertIn('Daily Double prices -140 to +140', held)

    def test_one_daily_double_a_day_counts_apart_from_the_parlay(self):
        ctx = football(MONDAY, 2)
        pick, _ = build(spec(2), ctx, MONDAY, 'daily-double')
        published = dict(pick, publishedAt=stamp(MONDAY))
        ctx.first = {pick['id']: published}
        ctx.latest = {}
        second = dict(pick, id='other')
        with mock.patch.object(gates, 'published_today', return_value=[(pick['id'], published)]):
            self.assertFalse(gates.longshot_one_per_day(second, ctx).ok)
            fun = dict(second, parlayStyle='stored-fun')
            self.assertTrue(gates.longshot_one_per_day(fun, ctx).ok)


class DailyParlay(unittest.TestCase):
    def test_the_parlay_is_favorites_at_plus_300_or_better(self):
        ctx = football(MONDAY, 5)
        pick, held = build(spec(2, line=2.5), ctx, MONDAY, 'fun')            # +120 legs are not favorites
        self.assertIsNone(pick)
        self.assertIn('leg range', held)
        pick, held = build(spec(3), ctx, MONDAY, 'fun')                      # three -300 legs: +137
        self.assertIn('+300 to +500', held)
        pick, held = build(spec(5), ctx, MONDAY, 'fun')                      # five -300 legs: +321
        self.assertIsNone(held)
        self.assertEqual((pick['odds'], pick['parlayStyle']), (321, 'stored-fun'))
        # Owner, Dec 1: the daily parlay tops out at +500; longer belongs to the weekend lotto.
        long = football(MONDAY, 6)
        for record in long.prop_odds.values():                       # six -220 legs: about +846
            for player in record['books']['draftkings']['markets']['rec'].values():
                player['alternates'][0]['over'] = -220
        self.assertIn('+300 to +500', build(spec(6), long, MONDAY, 'fun')[1] or '')
        # A coin-flip leg is refused even when the ticket would fit the band (owner's ECU -137, SMU -136).
        flip = football(MONDAY, 5)
        list(flip.prop_odds.values())[0]['books']['draftkings']['markets']['rec']['Player 1']['alternates'][0]['over'] = -140
        self.assertIn('leg range', build(spec(5), flip, MONDAY, 'fun')[1] or '')


class WeekendLotto(unittest.TestCase):
    def test_eight_legs_on_a_saturday(self):
        ctx = football(SATURDAY, 8)
        pick, held = build(spec(8, line=2.5), ctx, SATURDAY, 'lotto')
        self.assertIsNone(held)
        self.assertEqual(pick['parlayStyle'], 'stored-lotto')
        self.assertEqual(len(pick['legs']), 8)
        self.assertGreaterEqual(pick['odds'], 1500)
        self.assertTrue(gates.longshot_shape(pick, ctx).ok)
        import x_post
        self.assertEqual(x_post.parlay_head(pick, 'CFB'), f"🎰 {pick['odds']:+d} CFB full-slate lotto (DraftKings)")

    def test_needs_eight_legs_and_a_weekend(self):
        ctx = football(SATURDAY, 8)
        self.assertIn('8 to 16 legs', build(spec(7, line=2.5), ctx, SATURDAY, 'lotto')[1])
        monday = football(MONDAY, 8)
        self.assertIn('Saturday or Sunday', build(spec(8, line=2.5), monday, MONDAY, 'lotto')[1])

    def test_short_price_is_not_a_lotto(self):
        ctx = football(SATURDAY, 8)
        held = build(spec(8), ctx, SATURDAY, 'lotto')[1]                       # eight legs at -300 = +896
        self.assertIn('+1500 or longer', held)


class Exposure(unittest.TestCase):
    def test_an_ordinary_day_holds_the_standard_card(self):
        tuesday = datetime(2026, 12, 1, 15, tzinfo=timezone.utc)
        self.assertEqual(staking.limit(date(2026, 12, 1), {}, tuesday), 7)
        self.assertEqual(staking.limit(date(2026, 12, 5), {}, SATURDAY), 8)
        before = datetime(2026, 11, 29, 15, tzinfo=timezone.utc)
        self.assertEqual(staking.limit(date(2026, 11, 26), {}, before), 5)


class Checklist(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(daily_checklist.kind_of({'title': 'A over 4.5'}), 'straight')
        self.assertEqual(daily_checklist.kind_of({'parlayType': 'ladder', 'legs': [{}]}), 'ladder')
        self.assertEqual(daily_checklist.kind_of({'legs': [{}], 'parlayStyle': 'daily-double'}), 'daily-double')
        self.assertEqual(daily_checklist.kind_of({'legs': [{}], 'parlayStyle': 'stored-lotto'}), 'lotto')
        self.assertEqual(daily_checklist.kind_of({'legs': [{}], 'parlayStyle': 'stored-fun'}), 'parlay')
        self.assertIsNone(daily_checklist.kind_of({'personalTicket': True}))

    def test_five_straights_is_the_whole_day(self):
        # Owner, Nov 30: "5 straights a day." A primetime play takes one of the five; a sixth is refused.
        kick = '2026-12-03T01:15:00Z'                       # Wednesday Dec 2, 8:15 PM Eastern
        now = datetime(2026, 12, 2, 22, tzinfo=timezone.utc)
        rows = {f's{i}': {'title': f'P{i} over 4.5', 'kickoff': kick} for i in range(5)}
        rows['dd'] = {'legs': [{}], 'parlayStyle': 'daily-double', 'kickoff': kick}
        rows['pulled'] = {'title': 'Withdrawn', 'kickoff': kick, 'withdrawn': True}
        rows['tomorrow'] = {'title': 'Q over 1.5', 'kickoff': '2026-12-04T01:15:00Z'}
        loaded = (None, {}, rows, {})
        sixth = {'id': 'nfl-mnf', 'kickoff': kick}
        self.assertIn('five a day', daily_checklist.cap_refusal(sixth, now, loaded))
        self.assertIsNone(daily_checklist.cap_refusal({'id': 's4', 'kickoff': kick}, now, loaded))  # same play again
        self.assertIsNone(daily_checklist.cap_refusal({'id': 'x', 'kickoff': '2026-12-04T01:15:00Z'}, now, loaded))
        del rows['s4']
        self.assertIsNone(daily_checklist.cap_refusal(sixth, now, loaded))
        # Days before the rule keep their posted cards; nothing is rewritten.
        old = {f'o{i}': {'title': 'P over', 'kickoff': '2026-12-01T01:15:00Z'} for i in range(6)}
        self.assertIsNone(daily_checklist.cap_refusal({'id': 'n', 'kickoff': '2026-12-01T01:15:00Z'}, now,
                                                      (None, {}, old, {})))

    def test_a_full_card_says_stop(self):
        report = {'day': '2026-12-02', 'at': stamp(SATURDAY), 'slate': {'NBA': 8},
                  'firstStart': stamp(SATURDAY + timedelta(hours=1)),
                  'card': {'straight': [{'title': f'P{i}', 'odds': -110} for i in range(5)], 'daily-double': [],
                           'parlay': [], 'lotto': [], 'ladder': []},
                  'chef': True, 'climb': {'run': 6, 'step': 1, 'stake': 50, 'state': 'paused'},
                  'weekend': False, 'recapHold': None, 'needed': []}
        self.assertIn('do not add a sixth', daily_checklist.text(report))

    def test_text_lists_what_is_still_needed(self):
        report = {'day': '2026-12-05', 'at': stamp(SATURDAY), 'slate': {'CFB': 9, 'NBA': 3},
                  'firstStart': stamp(SATURDAY + timedelta(hours=1)),
                  'card': {'straight': [{'title': 'A over 4.5', 'odds': -110}], 'daily-double': [], 'parlay': [],
                           'lotto': [], 'ladder': []},
                  'chef': False, 'climb': {'run': 6, 'step': 1, 'stake': 50, 'state': 'due today'},
                  'weekend': True, 'recapHold': None,
                  'needed': ['4 more straight(s) (have 1 of 5)', 'the weekend full-slate lotto']}
        text = daily_checklist.text(report)
        self.assertIn('Straights 1/5: A over 4.5 -110', text)
        self.assertIn('first start 12:00 PM ET', text)
        self.assertIn("Yesterday's recap: done", text)
        self.assertIn('  - the weekend full-slate lotto', text)

    def test_the_climb_is_optional(self):
        ctx = SimpleNamespace(first={'step': {'parlayType': 'ladder', 'publishedAt': '2026-12-03T15:00:00Z'}},
                              latest={})
        state = {'open': False, 'run': 6, 'step': 2, 'stake': 90}
        with mock.patch('ladder.state', return_value=state):
            later = daily_checklist.climb_status(ctx, date(2026, 12, 9), True, SATURDAY)
            self.assertFalse(later['needed'])
            self.assertIn('optional', later['state'])
        with mock.patch('ladder.state', return_value=dict(state, open=True)):
            self.assertIn('open', daily_checklist.climb_status(ctx, date(2026, 12, 9), True, SATURDAY)['state'])


if __name__ == '__main__':
    unittest.main()
