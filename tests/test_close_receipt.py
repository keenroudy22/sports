"""Monday's market receipt (owner, Dec 1): did the price move our way after we posted?"""
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import close_receipt as c
import x_post


def row(player, line, odds, result, close, market='pts', side='over'):
    return dict(player=player, side=side, line=line, market=market, odds=odds, result=result, close=close)


ROWS = [row('Ace Bailey', 13.5, -114, 'win', {'kind': 'line', 'closeLine': 14.5, 'beat': True, 'lineMove': 1.0}),
        row('Immanuel Quickley', 7.5, -116, 'loss', {'kind': 'line', 'closeLine': 6.5, 'beat': False, 'lineMove': 1.0}, 'ast'),
        row('Cam Spencer', 4.5, -146, 'win', {'kind': 'price', 'closeOdds': -170, 'movePoints': 3.2, 'beat': True}, 'ast'),
        row('Kelly Oubre Jr.', 11.5, -102, 'win', {'kind': 'price', 'closeOdds': 100, 'movePoints': -0.5, 'beat': None}),
        row('Ayo Dosunmu', 20.5, -111, 'loss', {'kind': 'price', 'closeOdds': -105, 'movePoints': -1.3, 'beat': False})]
MONDAY = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)      # 10:00 AM Eastern


class MarketReceipt(unittest.TestCase):
    def test_the_week_before_a_monday(self):
        self.assertEqual(c.week_of(date(2026, 12, 7)), (date(2026, 11, 30), date(2026, 12, 6)))

    def test_counts_record_and_the_named_best_move(self):
        body = c.text(ROWS, date(2026, 11, 30), date(2026, 12, 6))
        for line in ('🧾 Did the market agree with us? Nov 30-Dec 6', '5 posted plays vs. the last price before each game:',
                     '✅ Moved our way: 2', '❌ Moved against us: 2', '➖ Held: 1', 'Record: 3-2',
                     'Best: Ace Bailey over 13.5 points closed at 14.5', '21+ only'):
            self.assertIn(line, body)
        self.assertLessEqual(x_post.tweet_length(body), x_post.LIMIT)
        self.assertEqual(x_post.x_style(body), [])

    def test_a_price_move_is_named_when_no_line_moved_our_way(self):
        rows = [r for r in ROWS if r['player'] != 'Ace Bailey'] + [dict(ROWS[0], close={'kind': 'price', 'closeOdds': -120, 'movePoints': 1.5, 'beat': True})]
        self.assertIn('Best: Cam Spencer over 4.5 assists -146 closed -170', c.text(rows, date(2026, 11, 30), date(2026, 12, 6)))

    def test_a_thin_week_and_an_all_bad_week(self):
        self.assertIsNone(c.text(ROWS[:4], date(2026, 11, 30), date(2026, 12, 6)), 'fewer than five plays with a close')
        bad = [dict(r, close={'kind': 'line', 'closeLine': 0, 'beat': False, 'lineMove': 1.0}) for r in ROWS]
        body = c.text(bad, date(2026, 11, 30), date(2026, 12, 6))
        self.assertIn('❌ Moved against us: 5', body, 'a bad week still posts')
        self.assertNotIn('Best:', body)

    def test_mondays_only_from_the_start_date_once_a_week(self):
        plan = c.post({'posts': []}, MONDAY, rows=ROWS)
        self.assertEqual(plan['key'], 'close:2026-11-30')
        self.assertEqual(plan['kind'], 'list')
        self.assertEqual(plan['due'], datetime(2026, 12, 7, 15, 45, tzinfo=timezone.utc))
        self.assertIsNone(c.post({'posts': [{'id': 'close:2026-11-30'}]}, MONDAY, rows=ROWS), 'once a week')
        self.assertIsNotNone(c.post({'posts': [{'id': 'close:2026-11-30', 'cancelledAt': 'x'}]}, MONDAY, rows=ROWS))
        self.assertIsNone(c.post({'posts': []}, datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc), rows=ROWS), 'Tuesday')
        self.assertIsNone(c.post({'posts': []}, datetime(2026, 11, 30, 15, 0, tzinfo=timezone.utc), rows=ROWS), 'before the start')
        self.assertIsNone(c.post({'posts': []}, datetime(2026, 12, 7, 23, 30, tzinfo=timezone.utc), rows=ROWS), 'after 6 PM')

    def test_house_posts_include_it(self):
        source = (Path(__file__).resolve().parents[1] / 'scripts' / 'receipts.py').read_text()
        self.assertIn('close_receipt.post(log_book, now)', source)


if __name__ == '__main__':
    unittest.main()
