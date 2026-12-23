import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import arbs

NOW = datetime(2026, 9, 29, 18, 0, tzinfo=timezone.utc)


def book(title, updated='2026-09-29T17:58:00Z', **markets):
    return {'title': title, 'updatedAt': updated, **markets}


class MathTests(unittest.TestCase):
    def test_equal_return_stakes_produce_a_real_locked_profit(self):
        split = arbs.allocation(298, -195, 181.55)
        self.assertAlmostEqual(split['firstStake'], 50, delta=.02)
        self.assertAlmostEqual(split['secondStake'], 131.55, delta=.02)
        self.assertAlmostEqual(split['profit'], 17.45, delta=.03)
        self.assertAlmostEqual(split['roi'], 9.61, delta=.02)

    def test_the_example_free_roll_is_not_called_guaranteed_profit(self):
        result = arbs.boost(298, 50, -195)
        self.assertEqual(result['freeRollHedge'], 97.5)
        self.assertEqual(result['freeRollDownside'], 0)
        self.assertEqual(result['freeRollUpside'], 51.5)
        self.assertEqual(result['equalHedge'], 131.55)
        self.assertEqual(result['lockedProfit'], 17.45)


class ScanTests(unittest.TestCase):
    def test_an_exact_total_arb_is_found_and_a_middle_is_not_mislabeled(self):
        record = {'gameId': 'NFL-1', 'kickoff': '2026-09-30T00:00:00Z', 'retrievedAt': '2026-09-29T17:59:00Z',
                  'books': {
                      'fanduel': book('FanDuel', total={'line': 41.5, 'over': 120, 'under': -140}),
                      'hardrockbet': book('Hard Rock Bet', total={'line': 41.5, 'over': -130, 'under': 115})}}
        hits = arbs.game_arbs(record, NOW, 'Bears at Lions')
        self.assertEqual(len(hits), 1)
        self.assertEqual((hits[0]['first']['book'], hits[0]['second']['book']), ('FanDuel', 'Hard Rock Bet'))
        self.assertGreater(hits[0]['profit'], 8)
        middle = {'gameId': 'NFL-1', 'kickoff': record['kickoff'], 'retrievedAt': record['retrievedAt'], 'books': {
            'fanduel': book('FanDuel', total={'line': 40.5, 'over': 120, 'under': -140}),
            'hardrockbet': book('Hard Rock Bet', total={'line': 42.5, 'over': -130, 'under': 115})}}
        self.assertEqual(arbs.game_arbs(middle, NOW), [], 'different lines can middle, but do not guarantee both outcomes')

    def test_discord_copy_is_time_sensitive_and_requires_the_listed_odds(self):
        hit = {'gameId': 'NFL-1', 'kind': 'game total', 'label': 'Bears at Lions total', 'line': 41.5,
               'first': {'bookKey': 'fanduel', 'book': 'FanDuel', 'side': 'over 41.5', 'price': 120},
               'second': {'bookKey': 'hardrockbet', 'book': 'Hard Rock Bet', 'side': 'under 41.5', 'price': -130},
               'firstStake': 36.63, 'secondStake': 63.37, 'return': 101.23, 'profit': 1.23, 'roi': 1.23}
        copy = arbs.message(hit)
        self.assertIn('MOVE FAST', copy)
        self.assertIn('VALID ONLY if both listed odds are still available or better', copy)
        self.assertIn("Not an official Kook'n play", copy)
        self.assertEqual(arbs.alert_id(hit), arbs.alert_id(dict(hit)), 'the same market has a stable dedupe id')

    def test_a_player_prop_needs_the_same_half_point_market_and_fresh_quotes(self):
        base = {'gameId': 'NFL-1', 'kickoff': '2026-09-30T00:00:00Z', 'retrievedAt': '2026-09-29T17:59:00Z'}
        record = dict(base, books={
            'fanduel': book('FanDuel', markets={'rec': {'Kalif Raymond': {'line': 3.5, 'over': 125, 'under': -150}}}),
            'hardrockbet': book('Hard Rock Bet', markets={'rec': {'Kalif Raymond': {'line': 3.5, 'over': -145, 'under': 120}}})})
        hits = arbs.prop_arbs(record, NOW)
        self.assertEqual(len(hits), 1)
        stale = dict(record, books={**record['books'], 'hardrockbet': book('Hard Rock Bet', '2026-09-29T17:20:00Z',
            markets={'rec': {'Kalif Raymond': {'line': 3.5, 'over': -145, 'under': 120}}})})
        self.assertEqual(arbs.prop_arbs(stale, NOW), [])
        whole = dict(record, books={
            'fanduel': book('FanDuel', markets={'rec': {'Kalif Raymond': {'line': 4, 'over': 125, 'under': -150}}}),
            'hardrockbet': book('Hard Rock Bet', markets={'rec': {'Kalif Raymond': {'line': 4, 'over': -145, 'under': 120}}})})
        self.assertEqual(arbs.prop_arbs(whole, NOW), [], 'a whole-number over/under can push and is not exhaustive')

    def test_a_wide_fanduel_draftkings_gap_is_a_middle_never_an_arb(self):
        base = {'gameId': 'CFB-1', 'kickoff': '2026-09-30T00:00:00Z', 'retrievedAt': '2026-09-29T17:59:00Z'}
        record = dict(base, books={
            'fanduel': {'markets': {'recYds': {'Adjatay Dabbs': {'line': 58.5, 'over': -114, 'under': -114}}}},
            'draftkings': {'markets': {'recYds': {'Adjatay Dabbs': {'line': 69.5, 'over': -114}}}}})
        hits = arbs.prop_middles(record, NOW)
        self.assertEqual(len(hits), 1, 'over the low FanDuel line, under the high DraftKings line')
        hit = hits[0]
        self.assertEqual((hit['low'], hit['high']), (58.5, 69.5))
        self.assertIsNone(hit['second']['price'], 'the DraftKings under is missing and is never invented')
        text = arbs.middle_message(hit)
        self.assertIn('not an arb', text)
        self.assertIn('59 to 69', text)
        self.assertIn('check the app', text)
        self.assertEqual(arbs.prop_arbs(record, NOW), [])
        priced = dict(base, books={
            'fanduel': {'markets': {'rec': {'X': {'line': 4.5, 'over': -114, 'under': -114}}}},
            'draftkings': {'markets': {'rec': {'X': {'line': 5.5, 'over': -110, 'under': -110}}}}})
        hit = arbs.prop_middles(priced, NOW)[0]
        self.assertIn('Lands 5: both win', arbs.middle_message(hit))
        self.assertLess(hit['worstMiss'], 0)
        self.assertIn('-$', arbs.middle_message(hit))
        plus = dict(base, books={
            'fanduel': {'markets': {'rec': {'X': {'line': 4.5, 'over': 120, 'under': -150}}}},
            'draftkings': {'markets': {'rec': {'X': {'line': 5.5, 'over': -150, 'under': 120}}}}})
        locked = arbs.middle_message(arbs.prop_middles(plus, NOW)[0])
        self.assertIn('about +$20 net', locked)
        self.assertIn('no loss at these prices', locked)
        self.assertNotIn('not an arb', locked)
        narrow = dict(base, books={
            'fanduel': {'markets': {'recYds': {'X': {'line': 62.5, 'over': -114, 'under': -114}}}},
            'draftkings': {'markets': {'recYds': {'X': {'line': 64.5, 'over': -114, 'under': -114}}}}})
        self.assertEqual(arbs.prop_middles(narrow, NOW), [], 'a two-yard window is not worth two vigs')
        pricey = dict(base, books={
            'fanduel': {'markets': {'recYds': {'X': {'line': 58.5, 'over': -160, 'under': 120}}}},
            'draftkings': {'markets': {'recYds': {'X': {'line': 69.5, 'over': -114, 'under': -114}}}}})
        self.assertEqual(arbs.prop_middles(pricey, NOW), [])
        other = dict(base, books={
            'fanduel': {'markets': {'recYds': {'X': {'line': 58.5, 'over': -114, 'under': -114}}}},
            'hardrockbet': {'markets': {'recYds': {'X': {'line': 69.5, 'over': -114, 'under': -114}}}}})
        self.assertEqual(arbs.prop_middles(other, NOW), [], "only the owner's two books")
        stale = dict(base, books={
            'fanduel': {'markets': {'rec': {'X': {'line': 4.5, 'over': 120, 'under': -150,
                                                    'updatedAt': '2026-09-29T17:20:00Z'}}}},
            'draftkings': {'markets': {'rec': {'X': {'line': 5.5, 'over': -150, 'under': 120}}}}})
        self.assertEqual(arbs.prop_middles(stale, NOW), [], "a quote's own old time keeps it out")
        started = dict(record, kickoff='2026-09-29T17:00:00Z')
        self.assertEqual(arbs.prop_middles(started, NOW), [])

    def test_started_or_stale_records_are_silent(self):
        record = {'gameId': 'NFL-1', 'kickoff': '2026-09-29T17:00:00Z', 'retrievedAt': '2026-09-29T17:59:00Z', 'books': {}}
        self.assertEqual(arbs.game_arbs(record, NOW), [])
        record.update(kickoff='2026-09-30T00:00:00Z', retrievedAt='2026-09-29T17:00:00Z')
        self.assertEqual(arbs.game_arbs(record, NOW), [])


class NoLossMiddles(unittest.TestCase):
    def scan(self, over, under, low=50.5, high=60.5):
        from unittest import mock
        def book(line, **prices):
            return {'updatedAt': arbs.stamp(NOW) if hasattr(arbs, 'stamp') else NOW.isoformat(),
                    'markets': {'recYds': {'A Player': {'line': line, **prices}}}}
        record = {'gameId': 'g', 'kickoff': (NOW + timedelta(hours=3)).isoformat(), 'retrievedAt': NOW.isoformat(),
                  'books': {'draftkings': book(low, over=over), 'fanduel': book(high, under=under)}}
        with mock.patch.object(arbs, 'latest_records', return_value={'g': record}), \
                mock.patch.object(arbs, 'game_names', return_value={}):
            return arbs.no_loss_middles('.', NOW)

    def test_only_a_pair_that_cannot_lose_pings(self):
        self.assertEqual(self.scan(-110, -110), [])            # an ordinary middle
        self.assertEqual(self.scan(-459, 492), [])            # 0.995%: never rounded up to the 1% floor
        self.assertEqual(self.scan(-110, None), [])            # a missing price is never assumed
        for over, under, low, high in ((-125, 200, 50.5, 60.5), (-150, 200, 50.5, 60.5), (110, 110, 50.5, 51.5)):
            hit = self.scan(over, under, low, high)[0]
            for stake, price in ((hit['firstStake'], over), (hit['secondStake'], under)):
                self.assertGreater(stake * arbs.decimal(price), hit['firstStake'] + hit['secondStake'])
            self.assertIn('either way', arbs.no_loss_message(hit))


if __name__ == '__main__':
    unittest.main()
