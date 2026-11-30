import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import gates
import stored_ticket as t

NOW = datetime(2026, 12, 6, 15, 0, tzinfo=timezone.utc)


def stamp(value):
    return value.strftime('%Y-%m-%dT%H:%M:%SZ')


def capture(name, market, line, over, under, alternates=()):
    return {'retrievedAt': stamp(NOW - timedelta(minutes=40)),
            'books': {'fanduel': {'title': 'FanDuel', 'markets': {market: {name: {
                'line': line, 'over': over, 'under': under,
                'alternates': [{'line': a, 'over': p} for a, p in alternates]}}}}}}


class StoredTicket(unittest.TestCase):
    def setUp(self):
        kick = stamp(NOW + timedelta(hours=3))
        self.games = {f'NFL-{i}': {'id': f'NFL-{i}', 'league': 'NFL', 'state': 'pre', 'kickoff': kick}
                      for i in (1, 2, 3)}
        self.ctx = SimpleNamespace(
            now=NOW, games=self.games, names={'11': 'Ann Able', '22': 'Ben Bell', '33': 'Cal Cole'},
            prop_odds={'NFL-1': capture('Ann Able', 'rec', 4.5, -110, -110, [(2.5, -250)]),
                       'NFL-2': capture('Ben Bell', 'recYds', 40.5, -115, -105),
                       'NFL-3': capture('Cal Cole', 'rushYds', 60.5, -110, -110)})
        reason = 'Five targets in each of his last four games in the same role.'
        self.spec = {'book': 'FanDuel', 'why': 'Three steady roles in three different games today.',
                     'risk': 'One short day from any of the three ends the ticket.',
                     'legs': [{'gameId': 'NFL-1', 'athleteId': '11', 'market': 'rec', 'line': 2.5,
                               'direction': 'over', 'reason': reason},
                              {'gameId': 'NFL-2', 'athleteId': '22', 'market': 'recYds', 'line': 40.5,
                               'direction': 'under', 'reason': reason},
                              {'gameId': 'NFL-3', 'athleteId': '33', 'market': 'rushYds', 'line': 60.5,
                               'direction': 'under', 'reason': reason}]}

    def legs(self, spec=None):
        return t.price_legs((spec or self.spec)['legs'], 'FanDuel', self.ctx, NOW)

    def test_prices_main_and_alternate_lines_from_the_capture(self):
        legs, held = self.legs()
        self.assertIsNone(held)
        self.assertEqual([l['odds'] for l in legs], [-250, -105, -110])
        self.assertEqual([l['alternate'] for l in legs], [True, False, False])
        self.assertEqual(legs[0]['title'], 'Ann Able 3+ receptions')
        self.assertEqual(legs[1]['title'], 'Ben Bell under 40.5 receiving yards')

    def test_ticket_price_is_the_product_of_leg_prices(self):
        self.assertEqual(t.combined([-110, -110]), 264)
        self.assertEqual(t.combined([-250, -105, -110]), 422)

    def test_a_line_the_book_does_not_list_is_refused(self):
        spec = dict(self.spec, legs=[dict(self.spec['legs'][0], line=3.5), *self.spec['legs'][1:]])
        self.assertIn('no stored price', self.legs(spec)[1])

    def test_an_alternate_under_has_no_stored_price(self):
        spec = dict(self.spec, legs=[dict(self.spec['legs'][0], direction='under'), *self.spec['legs'][1:]])
        self.assertIn('no stored price', self.legs(spec)[1])

    def test_stale_capture_and_missing_reason_hold(self):
        self.ctx.prop_odds['NFL-2']['retrievedAt'] = stamp(NOW - timedelta(hours=7))
        self.assertIn('within six hours', self.legs()[1])
        self.ctx.prop_odds['NFL-2']['retrievedAt'] = stamp(NOW)
        spec = dict(self.spec, legs=[dict(self.spec['legs'][0], reason='short'), *self.spec['legs'][1:]])
        self.assertIn('specific reason', self.legs(spec)[1])

    def ticket(self):
        legs, _ = self.legs()
        return {'selectionMethod': t.METHOD, 'parlayType': 'longshot', 'parlayStyle': 'stored-fun',
                'riskUnits': .25, 'book': 'FanDuel', 'legs': legs, 'odds': t.combined([l['odds'] for l in legs]),
                'why': self.spec['why'], 'risk': self.spec['risk'], 'priceEstimated': True,
                'quoteType': 'capture'}

    def test_refusal_shape_and_release_reprice(self):
        ticket = self.ticket()
        self.assertIsNone(t.refusal(ticket, self.ctx))
        self.assertIn('different game', t.refusal(dict(ticket, legs=[ticket['legs'][0]] * 2), self.ctx))
        self.assertIn('two to four', t.refusal(dict(ticket, legs=ticket['legs'][:1]), self.ctx))
        # A worse current price at release holds; a better one keeps the posted terms.
        self.ctx.prop_odds['NFL-3']['books']['fanduel']['markets']['rushYds']['Cal Cole']['under'] = -130
        self.assertIn('no longer holds', t.refusal(ticket, self.ctx, send_recheck=True))
        self.ctx.prop_odds['NFL-3']['books']['fanduel']['markets']['rushYds']['Cal Cole']['under'] = -102
        self.assertIsNone(t.refusal(ticket, self.ctx, send_recheck=True))

    def test_price_must_fit_the_fun_range_and_match_its_legs(self):
        ticket = self.ticket()
        self.assertIn('product of its leg prices', t.refusal(dict(ticket, odds=900), self.ctx))
        two = dict(ticket, legs=ticket['legs'][1:], odds=t.combined([l['odds'] for l in ticket['legs'][1:]]))
        self.assertIsNone(t.refusal(two, self.ctx))          # -105, -110 -> +281
        self.assertIn('prices +250', t.refusal(dict(ticket, legs=ticket['legs'][:2],
                                                     odds=t.combined([-250, -105])), self.ctx))

    def test_started_leg_and_effective_clock(self):
        ticket = self.ticket()
        self.games['NFL-2']['kickoff'] = stamp(NOW + timedelta(minutes=10))
        self.assertIn('release cutoff', t.refusal(ticket, self.ctx))
        self.assertIn('not effective', t.refusal(ticket, self.ctx, t.EFFECTIVE - timedelta(minutes=1)))

    def test_shared_gates_accept_this_route_only(self):
        ticket = dict(self.ticket(), legs=self.ticket()['legs'])
        ctx = SimpleNamespace(now=NOW, first={}, latest={})
        self.assertTrue(gates.longshot_shape(ticket, ctx).ok)
        self.assertTrue(gates.longshot_exact_ticket(ticket, ctx).ok)
        self.assertTrue(gates.alternate_parlay_frequency(ticket, ctx).ok)
        other = dict(ticket, selectionMethod=None)
        self.assertFalse(gates.longshot_exact_ticket(other, ctx).ok)
        self.assertFalse(gates.longshot_shape(dict(ticket, odds=2000), ctx).ok)

    def test_release_recheck_calls_the_route(self):
        source = (Path(__file__).resolve().parents[1] / 'scripts' / 'run.py').read_text(encoding='utf-8')
        self.assertIn('stored_ticket.refusal(pick, ctx, now, send_recheck=True)', source)


if __name__ == '__main__':
    unittest.main()
