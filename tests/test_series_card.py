"""The weekly series card (owner, Dec 21)."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import series_card
import ticket_kit

NOW = datetime(2026, 12, 22, 17, 0, tzinfo=timezone.utc)
SPEC = {'title': 'The Taste Test', 'line': 'Bet every player who hit five straight?', 'tag': 'Week 1', 'big': '351-286',
        'big_note': 'at real prices, 1u each', 'big_right': '-20.1u', 'big_right_note': 'the bill', 'heads': ['By stat', 'Units'],
        'rows': [{'name': 'Assists', 'detail': '54-35', 'right': '+6.2u', 'good': True},
                 {'name': 'Points', 'detail': '40-46', 'right': '-10.4u'}], 'foot': 'A streak is not a reason.'}


class SeriesCard(unittest.TestCase):
    def test_every_shape_passes_the_house_check(self):
        rows = [{'name': 'Shai Gilgeous-Alexander', 'detail': '30+ points · -300 DraftKings', 'right': '20 of 20', 'badge': True}]
        for spec in (SPEC, dict(SPEC, big=None, rows=rows * 8), dict(SPEC, rows=[])):
            self.assertEqual(ticket_kit.qa(series_card.card(spec, NOW), 'series'), [])

    def test_minus_signs_are_real_and_nothing_overflows(self):
        words = [n['text'] for n in series_card.card(SPEC, NOW).texts]
        self.assertIn('−20.1u', words)
        self.assertIn('351-286', words)
        self.assertIn('WED, DEC 23', [n['text'] for n in series_card.card(dict(SPEC, day='2026-12-23'), NOW).texts])
        for bad in (dict(SPEC, big=None, rows=[]), dict(SPEC, big=None, rows=SPEC['rows'] * 5), dict(SPEC, rows=SPEC['rows'] * 4 )):
            with self.assertRaises(ValueError):
                series_card.card(bad, NOW)


if __name__ == '__main__':
    unittest.main()
