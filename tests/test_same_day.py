import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import run
import same_day


def leg(number, odds=-130, day='2026-12-25'):
    return {'kind': 'leg', 'date': day, 'leg': number, 'bet': f'Bet {number}', 'game': 'A at B', 'time': '12:00 PM', 'odds': odds,
            'book': 'DraftKings', 'post': 'open-to-close:' + day}


def settle(number, result, day='2026-12-25'):
    return {'kind': 'settle', 'date': day, 'leg': number, 'result': result, 'final': '100-90'}


POSTED = {'open-to-close:2026-12-25'}


class SameDayTests(unittest.TestCase):
    def test_the_money_rides_and_a_push_keeps_it(self):
        day = same_day.runs([leg(1), settle(1, 'win'), leg(2, 100), settle(2, 'push'), leg(3, 100)])[0]
        self.assertEqual([(x['stake'], x['returns']) for x in day['legs']], [(100, 176.92), (176.92, 353.84), (176.92, 353.84)])
        self.assertEqual((day['state'], day['money']), ('open', 176.92))

    def test_a_loss_ends_it_and_four_settled_legs_finish_it(self):
        lost = [leg(1), settle(1, 'loss')]
        self.assertEqual([(d['state'], d['money']) for d in same_day.runs(lost)], [('ended', 0)])
        self.assertEqual(same_day.refusal(leg(2), lost, POSTED), 'That run is over')
        full = [row for n in range(1, 5) for row in (leg(n, -128), settle(n, 'win'))]
        self.assertEqual(same_day.runs(full)[0]['state'], 'done')

    def test_only_a_public_leg_in_order_goes_in_once(self):
        self.assertIsNone(same_day.refusal(leg(1), [], POSTED))
        self.assertIn('No public post', same_day.refusal(leg(1), [], set()))
        self.assertIn('already on the page', same_day.refusal(leg(1), [leg(1)], POSTED))
        self.assertIn('settled first', same_day.refusal(leg(2), [leg(1)], POSTED))
        self.assertIn('not on the page', same_day.refusal(settle(1, 'win'), [], POSTED))
        self.assertIn('already settled', same_day.refusal(settle(1, 'win'), [leg(1), settle(1, 'loss')], POSTED))

    def test_a_settled_leg_never_changes(self):
        self.assertEqual(same_day.runs([leg(1), settle(1, 'loss'), settle(1, 'win')])[0]['legs'][0]['result'], 'loss')

    def test_the_stored_file_reads_and_the_desk_may_commit_it(self):
        self.assertEqual(same_day.public()['runs'][-1]['legs'][0]['bet'], 'Wright State +2.5')
        self.assertTrue(run.allowed(same_day.STORE))


if __name__ == '__main__':
    unittest.main()
