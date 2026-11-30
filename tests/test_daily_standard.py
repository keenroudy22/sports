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
    def test_the_parlay_starts_at_plus_500(self):
        ctx = football(MONDAY, 3)
        pick, held = build(spec(2, line=2.5), ctx, MONDAY, 'fun')            # +120 x +120 = +384
        self.assertIsNone(pick)
        self.assertIn('+500 to +2500', held)
        pick, held = build(spec(3, line=2.5), ctx, MONDAY, 'fun')            # +965
        self.assertIsNone(held)
        self.assertEqual((pick['odds'], pick['parlayStyle']), (965, 'stored-fun'))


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

    def test_the_climb_is_due_after_two_days(self):
        ctx = SimpleNamespace(first={'step': {'parlayType': 'ladder', 'publishedAt': '2026-12-03T15:00:00Z'}},
                              latest={})
        open_state = {'open': False, 'run': 6, 'step': 2, 'stake': 90}
        with mock.patch('ladder.state', return_value=open_state):
            due = daily_checklist.climb_status(ctx, date(2026, 12, 5), True, SATURDAY)
            self.assertTrue(due['needed'])
            soon = daily_checklist.climb_status(ctx, date(2026, 12, 4), True, SATURDAY)
            self.assertFalse(soon['needed'])
            quiet = daily_checklist.climb_status(ctx, date(2026, 12, 8), False, SATURDAY)
            self.assertFalse(quiet['needed'])
        with mock.patch('ladder.state', return_value=dict(open_state, open=True)):
            self.assertIn('open', daily_checklist.climb_status(ctx, date(2026, 12, 9), True, SATURDAY)['state'])


if __name__ == '__main__':
    unittest.main()
