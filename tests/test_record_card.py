import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import record_card
import ticket_cards


def pick(i, day, result, chef=True):
    return {'id': f'p{i}', 'dailyChefDay': day if chef else None, 'kickoff': day + 'T23:00:00Z', 'result': result,
            'displayTitle': f'Player {i} UNDER 5.5 rebounds', 'resultDetail': '2 rebounds · cleared by 3.5'}


class RecordCard(unittest.TestCase):
    def test_it_keeps_every_graded_chef_pick_in_the_window_losses_included(self):
        record = {'picks': [pick(1, '2026-11-28', 'win'), pick(2, '2026-11-30', 'loss'), pick(3, '2026-12-01', 'win'),
                            pick(4, '2026-12-02', 'win', chef=False)],
                  'nbaPicks': [pick(5, '2026-12-03', 'win'), pick(6, '2026-12-04', None)]}
        rows = record_card.chef_rows(record, '2026-11-29')
        self.assertEqual([r['result'] for r in rows], ['loss', 'win', 'win'])
        self.assertEqual(rows[0]['made'], '2 rebounds')
        self.assertEqual(record_card.summary(rows), (2, 1, 2))

    def test_the_card_draws_the_record_and_every_row(self):
        rows = [{'title': f'Player {i} UNDER 5.5 rebounds', 'made': '2 rebounds', 'result': 'loss' if i == 3 else 'win'}
                for i in range(10)]
        svg = ticket_cards.record_card({'label': "Chef's Picks", 'record': '9-1', 'since': 'since Nov 29',
                                        'pills': ['3 straight cashed'], 'rows': rows}).svg()
        for words in ('9-1', 'SINCE NOV 29', '3 STRAIGHT CASHED', 'Player 9'):
            self.assertIn(words, svg)


if __name__ == '__main__':
    unittest.main()
