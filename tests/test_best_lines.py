"""The short Favorite lines list: only checkable reasons, one line a player, nobody already on a posted play."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import best_lines as best  # noqa: E402

NOW = datetime(2026, 12, 30, 15, tzinfo=timezone.utc)
TIP = '2026-12-31T00:00:00Z'
GAME = {'id': 'NBA-1', 'kickoff': TIP, 'teams': {'away': {'id': '1', 'name': 'Away'}, 'home': {'id': '2', 'name': 'Home'}},
        'out': {'1': [{'name': 'Big Star', 'status': 'Out', 'minutes': 33}]}}


def boxes(scores, star_until):
    """One game a day; the star plays the first `star_until`."""
    out = []
    for i, points in enumerate(scores):
        players = [{'id': '10', 'name': 'Role Man', 'team': '1', 'stats': {'pts': points, 'min': 30}}]
        if i < star_until:
            players.append({'id': '11', 'name': 'Big Star', 'team': '1', 'stats': {'pts': 25, 'min': 33}})
        else:
            players.append({'id': '11', 'name': 'Big Star', 'team': '1', 'dnp': True, 'stats': {}})
        out.append({'eventId': f'NBA-{90 + i}', 'kickoff': f'2026-12-{i + 1:02d}T00:00:00Z', 'season': 2027, 'seasonType': 2, 'players': players})
    return out


def row(book, line, over=-110, under=-110, **extra):
    return {'eventId': '1', 'athleteId': '10', 'name': 'Role Man', 'stat': 'pts', 'line': line, 'over': over, 'under': under, 'book': book,
            'kickoff': TIP, 'sourceAt': '2026-12-30T14:00:00Z', **extra}


def day_of(value):
    return value[:10]


class BestLines(unittest.TestCase):
    def build(self, rows, games, quotes=(), **game):
        return best.basketball(rows, [dict(GAME, **game)], games, 2027, NOW, quotes)

    def test_a_better_number_at_a_fair_price_is_a_reason(self):
        games = boxes([20] * 12, 0)
        found = self.build([row('DraftKings', 15.5), row('FanDuel', 17.5)], games, out={})
        self.assertEqual([(r['direction'], r['book'], r['line'], r['kind']) for r in found], [('over', 'DraftKings', 15.5, 'gap')])
        self.assertIn('DraftKings has 15.5 and FanDuel has 17.5. You need 2 fewer at DraftKings.', found[0]['reason'])
        self.assertEqual(self.build([row('DraftKings', 15.5, over=-150), row('FanDuel', 17.5)], games, out={}), [],
                         'extra juice for the better number is not a better number')
        self.assertEqual(self.build([row('DraftKings', 17.5), row('FanDuel', 15.5, over=-400)], games, out={}), [],
                         'the worse number never wins because the better one is priced out')
        self.assertEqual(self.build([{k: v for k, v in row('DraftKings', 15.5).items() if k != 'sourceAt'}, row('FanDuel', 17.5)], games, out={}), [])
        self.assertEqual(self.build([row('DraftKings', 15.5), row('FanDuel', 15.5)], games, out={}), [], 'no gap, no reason')

    def test_a_teammate_who_just_went_out_is_a_reason_and_an_old_absence_is_not(self):
        fresh = boxes([10, 10, 20, 10, 20, 10, 20, 10, 20, 10, 20, 10], 12)
        for i in (2, 4, 6, 8, 10):
            fresh[i]['players'][1] = {'id': '11', 'name': 'Big Star', 'team': '1', 'dnp': True, 'stats': {}}
        found = self.build([row('FanDuel', 14.5)], fresh)
        self.assertEqual([(r['direction'], r['kind']) for r in found], [('over', 'out')])
        self.assertEqual(found[0]['reason'], 'Big Star is out. Role Man averages 20 points in 5 games without Star this season and 10 with.')
        self.assertEqual(self.build([row('FanDuel', 14.5)], boxes([10] * 6 + [20] * 6, 6)), [], 'missed the last six: already in the price')

    def test_held_stale_and_started_lines_never_list(self):
        games = boxes([20] * 12, 0)
        pair = lambda **extra: [row('DraftKings', 15.5, **extra), row('FanDuel', 17.5, **extra)]  # noqa: E731
        for extra in ({'hold': 'Availability: Questionable'}, {'sourceAt': '2026-12-30T09:00:00Z'}, {'kickoff': '2026-12-30T14:30:00Z'}):
            self.assertEqual(self.build(pair(**extra), games, out={}), [])

    def test_choose_skips_posted_players_and_caps_games_and_people(self):
        base = {'kickoff': TIP, 'gameId': 'NBA-1', 'name': 'x', 'weight': [1, .1]}
        rows = [dict(base, athleteId=str(i), weight=[1, i / 10]) for i in range(4)] + [dict(base, athleteId='3', weight=[1, .01])]
        picks = [{'posted': True, 'legs': [{'athleteId': '3'}]}, {'posted': True, 'athleteId': '2', 'result': 'win'}]
        kept = best.choose(rows, picks, NOW, day_of)
        self.assertEqual([r['athleteId'] for r in kept], ['2', '1'])
        self.assertNotIn('weight', kept[0])
        self.assertEqual(best.choose(rows, [], NOW + timedelta(days=2), day_of), [])

    def test_line_moves_keep_only_changes(self):
        quote = lambda at, spread, total: {'book': 'DraftKings', 'retrievedAt': at, 'current': {'home': {'spreadLine': spread}, 'total': {'line': total}}}  # noqa: E731
        self.assertEqual(best.line_history([quote('b', -3, 220), quote('a', -3, 220), quote('c', -4, 220)]), [['a', -3, 220], ['c', -4, 220]])
        self.assertEqual(best.line_history([quote('a', -3, 220)]), [])
        self.assertEqual(best.moved([('a', 5.5), ('b', 6.5)], 6.5), [['a', 5.5], ['b', 6.5]])
        self.assertEqual(best.moved([('a', 5.5), ('b', 6.5)], 5.5), [])

    def test_a_football_gap_needs_a_fresh_read_and_a_fair_price(self):
        gap = {'gameId': 'CFB-9', 'player': 'A Man', 'stat': 'recYds', 'book': 'FanDuel', 'line': 40.5, 'odds': -114, 'other': 'DraftKings',
               'otherLine': 50.5, 'otherOdds': 100, 'gap': .22, 'readAt': '2026-12-30T14:00:00Z', 'kickoff': TIP}
        game = {'id': 'CFB-9', 'away': {'name': 'A'}, 'home': {'name': 'B'}}
        find = lambda name, gid: ('77', [{'stats': {'recYds': 45}}] * 6)  # noqa: E731
        found = best.gridiron([gap], [game], find, NOW)
        self.assertEqual(found[0]['reason'], 'FanDuel has 40.5 and DraftKings has 50.5, 22% apart. You need 10 fewer at FanDuel.')
        self.assertEqual(best.gridiron([gap], [game], find, NOW, lambda g, name: name == 'A Man'), [], 'on the injury report')
        self.assertEqual(best.gridiron([dict(gap, odds=-150)], [game], find, NOW), [])
        self.assertEqual(best.gridiron([dict(gap, readAt='2026-12-30T08:00:00Z')], [game], find, NOW), [])


if __name__ == '__main__':
    unittest.main()
