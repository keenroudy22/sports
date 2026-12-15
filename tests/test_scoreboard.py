import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prop_lines
import scoreboard as sb


def game(home_points=27, away_points=20, spread=-3.0, total=44.5, open_spread=-2.5, week=1, season_type=2):
    market = {'close': {'spread': spread, 'total': total}, 'open': {'spread': open_spread, 'total': total}}
    return {'league': 'NFL', 'eventId': '1', 'season': 2026, 'week': week, 'seasonType': season_type,
            'kickoff': '2026-09-13T17:00Z', 'home': {'id': 'H', 'abbreviation': 'H', 'score': home_points},
            'away': {'id': 'A', 'abbreviation': 'A', 'score': away_points}, 'market': market, 'players': []}


class GradingTests(unittest.TestCase):
    def test_a_price_stored_as_a_line_is_no_line(self):
        # Some 2023 records hold the provider's price where the line belongs. That is not a 115-point favourite.
        row = sb.grade(game(spread=-115, total=-110, open_spread=-110), margin=5.0, total=41.0)
        self.assertIsNone(row['closeMargin'])
        self.assertIsNone(row['closeTotal'])
        self.assertIsNone(row['side'])
        self.assertIsNone(row['ou'])
        self.assertNotIn('closerMargin', row)
        self.assertNotIn('movedToward', row)

    def test_a_forecast_takes_the_side_it_disagrees_with_the_close_on(self):
        row = sb.grade(game(), margin=5.0, total=41.0)
        self.assertEqual((row['winner'], row['closeMargin'], row['side'], row['ou']), ('W', 3.0, 'W', 'L'))
        self.assertEqual(sb.grade(game(), margin=1.0, total=50)['side'], 'L')
        self.assertIsNone(sb.grade(game(), margin=3.0, total=44.5)['side'], 'agreeing with the close takes no side')
        self.assertEqual(sb.grade(game(home_points=23, away_points=20), margin=5.0, total=41)['side'], 'P')

    def test_straight_up_winners_are_separate_from_the_spread(self):
        self.assertEqual(sb.grade(game(), margin=1.0, total=44.0)['winner'], 'W')
        self.assertEqual(sb.grade(game(), margin=-1.0, total=44.0)['winner'], 'L')
        self.assertEqual(sb.grade(game(home_points=20, away_points=20), margin=1.0, total=44.0)['winner'], 'P')
        self.assertIsNone(sb.grade(game(), margin=0.0, total=44.0)['winner'], 'an even forecast picks no winner')

    def test_an_upset_call_is_a_winner_pick_against_the_closing_favorite(self):
        # Home closed a 3-point favorite and won 27-20.
        self.assertIsNone(sb.grade(game(), margin=1.0, total=44.0)['upset'], 'picking the favorite is no upset call')
        self.assertEqual(sb.grade(game(), margin=-2.0, total=44.0)['upset'], 'L')
        self.assertEqual(sb.grade(game(home_points=17), margin=-2.0, total=44.0)['upset'], 'W')
        self.assertIsNone(sb.grade(game(spread=0.0), margin=-2.0, total=44.0)['upset'], "a pick'em has no underdog")
        rows = [sb.row_for(game(week=1), 'v2.0', None, sb.grade(game(week=1), m, 44.0)) for m in (5, -2)]
        self.assertEqual(sb.group(rows)[0]['summary']['upset'], [0, 1, 0])

    def test_closer_than_the_close_and_market_movement_toward_the_model(self):
        row = sb.grade(game(), margin=6.0, total=46.0)
        self.assertTrue(row['closerMargin'])                   # 1 point off vs 4
        self.assertTrue(row['movedToward'])                    # opened 2.5, closed 3, model 6
        self.assertFalse(sb.grade(game(), margin=1.0, total=46.0)['movedToward'])
        self.assertNotIn('movedToward', sb.grade(game(open_spread=-3.0), margin=6.0, total=46.0))

    def test_ranges_and_probabilities_are_scored_when_present(self):
        row = sb.grade(game(), margin=6.0, total=46.0, sd=13.0, home_prob=0.7)
        self.assertTrue(row['within80'])
        self.assertAlmostEqual(row['brier'], 0.09)
        self.assertNotIn('brier', sb.grade(game(20, 20), 6.0, 46.0, 13.0, 0.7), 'a tie has no winner to score')

    def test_summaries_count_records_and_misses_by_week(self):
        rows = [sb.row_for(game(week=w), 'v2.0', None, sb.grade(game(week=w), m, 44.0)) for w, m in ((1, 5), (1, 1), (2, 5))]
        grouped = sb.group(rows)
        self.assertEqual(len(grouped), 1)
        self.assertEqual(grouped[0]['summary']['winner'], [3, 0, 0])
        self.assertEqual(grouped[0]['summary']['side'], [2, 1, 0])
        self.assertEqual(grouped[0]['updatedThrough'], '2026-09-13T17:00Z')
        self.assertEqual([w['week'] for w in grouped[0]['weeks']], ['1', '2'])
        self.assertEqual(grouped[0]['summary']['marginMiss'], round((2 + 6 + 2) / 3, 2))

    def test_timestamps_compare_as_instants_not_text(self):
        self.assertFalse(sb.before('2026-09-18T00:15:00Z', '2026-09-18T00:15Z'))
        self.assertTrue(sb.before('2026-09-18T00:14:59Z', '2026-09-18T00:15Z'))


class PickTests(unittest.TestCase):
    def test_prop_titles_parse_into_direction_line_and_market(self):
        self.assertEqual(sb.parse_prop({'title': 'Jahmyr Gibbs OVER 29.5 receiving yards'}), ('OVER', 29.5, 'recYds'))
        self.assertEqual(sb.parse_prop({'title': 'Patrick Mahomes UNDER 21.5 completions'}), ('UNDER', 21.5, 'cmp'))
        self.assertIsNone(sb.parse_prop({'title': 'Anytime touchdown: someone'}))

    def test_clv_is_positive_when_the_posted_number_beat_the_last_pregame_line(self):
        g = game()
        g['players'] = [{'id': '9', 'name': 'Jahmyr Gibbs', 'team': 'H'}]
        report = {'league': 'NFL', 'publishedAt': '2026-09-12T12:00:00Z'}
        over = {'id': 'p1', 'title': 'Jahmyr Gibbs OVER 29.5 receiving yards', 'gameIds': ['NFL-1'], 'status': 'active'}
        under = {'id': 'p2', 'title': 'Jahmyr Gibbs UNDER 33.5 receiving yards', 'gameIds': ['NFL-1'], 'status': 'active'}
        observations = {('NFL-1', '9', 'recYds'): [('2026-09-13T14:00:00Z', 31.5, -110, 'OVER', 'DraftKings', 'x'),
                                                   ('2026-09-13T18:00:00Z', 40.5, -110, 'OVER', 'DraftKings', 'late')]}
        rows = {r['id']: r for r in sb.pick_rows([('r.json', {**report, 'props': [over, under]})],
                                                 {'NFL-1': g}, {}, observations)}
        self.assertEqual((rows['p1']['closeLine'], rows['p1']['clv']), (31.5, 2.0), 'an observation after kickoff is ignored')
        self.assertEqual(rows['p2']['clv'], 2.0)
        self.assertEqual(rows['p1']['minutesBeforeKickoff'], 180)

    def test_spread_and_total_picks_use_the_espn_close(self):
        report = {'league': 'NFL', 'publishedAt': '2026-09-12T12:00:00Z'}
        picks = [{'id': 's', 'title': 'H -2.5', 'marketType': 'spread', 'direction': 'home', 'line': -2.5, 'gameIds': ['NFL-1']},
                 {'id': 'a', 'title': 'A +3.5', 'marketType': 'spread', 'direction': 'away', 'line': 3.5, 'gameIds': ['NFL-1']},
                 {'id': 't', 'title': 'Under 46.5', 'marketType': 'total', 'direction': 'under', 'line': 46.5, 'gameIds': ['NFL-1']}]
        rows = {r['id']: r for r in sb.pick_rows([('r.json', {**report, 'gamePicks': picks})], {'NFL-1': game()}, {}, {})}
        self.assertEqual(rows['s']['clv'], 0.5)   # took -2.5, closed -3
        self.assertEqual(rows['a']['clv'], 0.5)   # took +3.5, closed +3
        self.assertEqual(rows['t']['clv'], 2.0)   # took under 46.5, closed 44.5


class PropLineTests(unittest.TestCase):
    def item(self, athlete, name, current, opening=None):
        return {'athlete': {'$ref': f'/athletes/{athlete}'}, 'type': {'name': name},
                'current': {'target': {'value': current}}, 'open': {'target': {'value': opening or current}}}

    def test_main_lines_are_kept_and_disagreeing_ladders_dropped(self):
        payload = {'items': [
            self.item(1, 'Total Receiving Yards (incl. overtime)', 55.5, 52.5),
            self.item(1, 'Total Receiving Yards (incl. overtime)', 55.5, 52.5),  # the other side, same numbers
            self.item(2, 'Total Rushing Yards (incl. overtime)', 60.5),
            self.item(2, 'Total Rushing Yards (incl. overtime)', 70.5),          # an alternate: ambiguous
            self.item(3, 'Receiving Yards Milestones', 50),
            self.item(3, 'Total Receptions (incl. overtime)', 4.5)]}
        self.assertEqual(prop_lines.parse(payload), {'1': {'recYds': [55.5, 52.5]}, '3': {'rec': [4.5, 4.5]}})


if __name__ == '__main__':
    unittest.main()


class FeedLineTests(unittest.TestCase):
    def test_college_lines_are_the_priced_feeds_last_main_numbers_before_kickoff(self):
        import json
        import tempfile
        game = {'league': 'CFB', 'eventId': '1', 'kickoff': '2026-10-03T16:00Z', 'players': [{'id': '10', 'name': 'Player Ten'}]}
        records = [{'gameId': 'CFB-1', 'retrievedAt': '2026-10-03T12:00:00Z',
                    'books': {'draftkings': {'markets': {'recYds': {'Player Ten': {'line': 55.5, 'over': -115, 'under': -105}}}}}},
                   {'gameId': 'CFB-1', 'retrievedAt': '2026-10-03T15:00:00Z',
                    'books': {'draftkings': {'markets': {'recYds': {'Player Ten Jr.': {'line': 57.5, 'over': -110, 'under': -110}}}}}},
                   {'gameId': 'CFB-1', 'retrievedAt': '2026-10-03T16:30:00Z',
                    'books': {'draftkings': {'markets': {'recYds': {'Player Ten': {'line': 60.5, 'over': -110, 'under': -110}}}}}}]
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'cfb-2026.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in records))
            lines = sb.feed_lines({'CFB-1': game}, root=folder)
        self.assertEqual(lines, {'CFB-1': ('2026-10-03T15:00:00Z', {'10': {'recYds': [57.5, None]}})},
                         'the last line before kickoff, never one taken after it')


class SnapshotSelectionTests(unittest.TestCase):
    def test_the_grade_uses_the_last_regular_snapshot_and_skips_late_ones(self):
        games = {'NFL-1': dict(game(), id='NFL-1')}

        def snap(at, **over):
            return {'gameId': 'NFL-1', 'model': 'v2.0', 'publishedAt': at, 'margin': 4.0, 'total': 44.0,
                    'sd': {'margin': 13.0, 'total': 12.0}, 'homeWinProb': 0.6, **over}
        rows, final = sb.v2_rows(games, [snap('2026-09-13T10:00Z'), snap('2026-09-13T15:30Z', margin=6.0),
                                         snap('2026-09-13T16:30Z', margin=9.0, late=True), snap('2026-09-13T17:30Z', margin=1.0)])
        self.assertEqual(final['NFL-1']['margin'], 6.0, 'the late line and the post-kickoff line are not the graded forecast')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['margin'], 6.0)


class SettleValueTests(unittest.TestCase):
    def test_a_missing_category_is_zero_but_a_broken_row_is_unknown(self):
        import scoreboard
        self.assertEqual(scoreboard.settle_value({'id': '7', 'rushYds': 12}, 'recYds'), 0)
        self.assertEqual(scoreboard.settle_value({'id': '7', 'rec': 5, 'recYds': 41}, 'recYds'), 41)
        self.assertIsNone(scoreboard.settle_value({'id': '7', 'rec': 5}, 'recYds'))
        self.assertIsNone(scoreboard.settle_value({'id': '7', 'rec': 5, 'rushYds': 9}, 'rushRecYds'))
        self.assertEqual(scoreboard.settle_value({'id': '7', 'rec': 2, 'recYds': 20}, 'rushRecYds'), 20)
