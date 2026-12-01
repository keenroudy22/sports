"""The closing-price tracker (owner, Dec 1): did our posted price beat the last pre-game price?"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import closing_line as c


class Compare(unittest.TestCase):
    def test_same_line_price_moves_are_measured_on_our_side(self):
        # Quickley over 7.5 assists posted -116/-114; the close was +111/-146: about six points against.
        move = c.compare('over', 7.5, -116, -114, {'line': 7.5, 'over': 111, 'under': -146})
        self.assertEqual(move['kind'], 'price')
        self.assertFalse(move['beat'])
        self.assertLess(move['movePoints'], -5)
        toward = c.compare('under', 4.5, -123, 101, {'line': 4.5, 'over': 110, 'under': -140})
        self.assertTrue(toward['beat'])
        flat = c.compare('over', 11.5, -102, -125, {'line': 11.5, 'over': -103, 'under': -124})
        self.assertIsNone(flat['beat'])

    def test_a_moved_number_counts_by_who_holds_the_better_line(self):
        self.assertTrue(c.compare('over', 13.5, -114, -110, {'line': 14.5, 'over': -110, 'under': -110})['beat'])
        self.assertFalse(c.compare('over', 7.5, 101, -125, {'line': 6.5, 'over': -110, 'under': -110})['beat'])
        self.assertTrue(c.compare('under', 10.5, -110, -110, {'line': 9.5, 'over': -110, 'under': -110})['beat'])

    def test_missing_or_one_sided_quotes_are_not_judged(self):
        self.assertIsNone(c.compare('over', 4.5, -110, -110, None))
        self.assertIsNone(c.compare('over', 4.5, -110, None, {'line': 4.5, 'over': -120, 'under': 100}))

    def test_summary_counts_beats_losses_and_records(self):
        rows = [dict(league='NBA', market='pts', side='over', result='win',
                     close={'kind': 'price', 'movePoints': 3.0, 'beat': True}),
                dict(league='NBA', market='pts', side='over', result='loss',
                     close={'kind': 'line', 'beat': False}),
                dict(league='NBA', market='pts', side='over', result=None, close=None)]
        top = next(s for s in c.summary(rows) if s['league'] == 'all')
        self.assertEqual((top['plays'], top['beatClose'], top['lostClose'], top['averageMovePoints'], top['record']),
                         (2, 1, 1, 3.0, '1-1'))


if __name__ == '__main__':
    unittest.main()
