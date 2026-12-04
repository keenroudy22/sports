import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import book_gaps
import football_pick_check

NOW = datetime(2026, 12, 4, 12, 40, tzinfo=timezone.utc)
stamp = lambda when: when.strftime('%Y-%m-%dT%H:%MZ')
line = lambda number, over=-114, under=-114: {'line': number, 'over': over, 'under': under}


def capture(kick, read, draftkings, fanduel, game='CFB-1'):
    return {'gameId': game, 'kickoff': stamp(NOW + timedelta(hours=kick)), 'retrievedAt': stamp(NOW - timedelta(hours=read)),
            'books': {'draftkings': {'markets': draftkings}, 'fanduel': {'markets': fanduel}}}


class BookGaps(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for folder in ('data/boxscores', 'data/prop-odds'):
            (self.root / folder).mkdir(parents=True)

    def save(self, *rows):
        (self.root / 'data/prop-odds/cfb-2026.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows))

    def test_it_names_the_over_at_the_lower_number_whichever_book_has_it(self):
        self.save(capture(12, 1, {'recYds': {'Lee End': line(57.5, -127, None), 'Sam Wide Jr.': line(30.5)},
                                  'rushYds': {'Run Back': line(57.5)}},
                          {'recYds': {'Lee End': line(45.5, -118, -112), 'Sam Wide': line(40.5)},
                           'rushYds': {'Run Back': line(45.5)}}))   # a rushing gap is not a proven edge, so it is not listed
        self.assertEqual([(r['player'], r['stat'], r['book'], r['line'], r['odds'], r['other'], r['otherLine'])
                          for r in book_gaps.board(NOW, self.root)],
                         [('Sam Wide Jr.', 'recYds', 'DraftKings', 30.5, -114, 'FanDuel', 40.5),
                          ('Lee End', 'recYds', 'FanDuel', 45.5, -118, 'DraftKings', 57.5)])

    def test_close_lines_alternates_and_one_book_say_nothing(self):
        self.save(capture(12, 1, {'recYds': {'Close': line(50.5), 'Alternate': line(59.5, 250, None), 'Alone': line(40.5)}},
                          {'recYds': {'Close': line(46.5), 'Alternate': line(34.5)}}))
        self.assertEqual(book_gaps.board(NOW, self.root), [])
        with redirect_stdout(io.StringIO()) as said:
            book_gaps.main(NOW, self.root)
        self.assertIn('No NFL or CFB receiving line', said.getvalue())

    def test_it_reads_the_newest_capture_and_only_games_within_sixteen_hours(self):
        apart, level = {'recYds': {'A B': line(60.5)}}, {'recYds': {'A B': line(40.5)}}
        self.save(capture(12, 5, apart, level), capture(12, 1, level, level),
                  capture(30, 1, apart, level, 'CFB-2'), capture(-1, 2, apart, level, 'CFB-3'), capture(3, 1, apart, level, 'CFB-4'))
        self.assertEqual([r['gameId'] for r in book_gaps.board(NOW, self.root)], ['CFB-4'])

    def test_the_player_check_says_it_too_and_gives_a_quarterback_no_carry_share(self):
        def final(days):
            players = [{'id': '5', 'name': 'Run Back', 'team': '1', 'car': 15, 'rushYds': 70, 'att': 0},
                       {'id': '6', 'name': 'Quarter Back', 'team': '1', 'car': 6, 'rushYds': 25, 'att': 25}]
            return {'eventId': str(days), 'kickoff': stamp(NOW - timedelta(days=days)), 'league': 'CFB', 'extractor': 1,
                    'hash': str(days), 'home': {'id': '1', 'abbreviation': 'UTAH'}, 'away': {'id': '2', 'abbreviation': 'TTU'},
                    'players': players}
        (self.root / 'data/boxscores/cfb-2026.jsonl').write_text(''.join(json.dumps(final(d)) + '\n' for d in (21, 14, 7)))
        self.save(capture(12, 1, {'rushYds': {'Run Back': line(57.5), 'Quarter Back': line(35.5)}, 'recYds': {'Run Back': line(17.5)}},
                          {'rushYds': {'Run Back': line(45.5), 'Quarter Back': line(32.5)}, 'recYds': {'Run Back': line(12.5)}}))
        back, passer = (football_pick_check.check(name, NOW, self.root) for name in ('Run Back', 'Quarter Back'))
        self.assertIn('BOOKS FAR APART: FanDuel 12.5, DraftKings 17.5', football_pick_check.text(back, self.root))
        self.assertNotIn('BOOKS FAR APART', football_pick_check.text(passer, self.root))
        self.assertEqual((back['carryShare'], passer['carryShare'], passer['warnings']), (100, None, []))


if __name__ == '__main__':
    unittest.main()
