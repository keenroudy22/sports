import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import passed_today
import play_case
import release_queue

NOW = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)
FOOTBALL = {'id': 'a', '_player': 'Colby Parkinson', 'title': 'Colby Parkinson OVER 2.5 receptions'}
NBA = {'id': 'b', 'player': 'Luka Dončić'}
TICKET = {'id': 'c', 'legs': [{'player': 'Colby Parkinson', 'title': 'Colby Parkinson 2+ catches'}, {'title': 'Rams +5.5'}]}


class RuledOut(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patch = mock.patch.object(passed_today, 'CONF', Path(folder.name))
        patch.start()
        self.addCleanup(patch.stop)

    def run_main(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            passed_today.main(list(args), now=NOW)
        return json.loads(out.getvalue())

    def test_a_player_ruled_out_stays_out_all_day_and_only_that_day(self):
        self.assertIsNone(passed_today.refusal(FOOTBALL, NOW))
        self.run_main('add', 'colby parkinson', '--why', 'two targets in each of his last two')
        self.assertIn('two targets in each', passed_today.refusal(FOOTBALL, NOW + timedelta(hours=8)))
        self.assertIn('final for the day', passed_today.refusal({'title': FOOTBALL['title']}, NOW))
        self.assertIsNone(passed_today.refusal(NBA, NOW))
        self.assertIsNone(passed_today.refusal(FOOTBALL, NOW + timedelta(days=1)))

    def test_tickets_are_left_alone_unless_asked(self):
        self.run_main('add', 'Colby Parkinson', '--why', 'thin role')
        self.assertIsNone(passed_today.refusal(TICKET, NOW))
        self.run_main('add', 'Colby Parkinson', '--why', 'thin role', '--tickets')
        self.assertIn('Colby Parkinson', passed_today.refusal(TICKET, NOW))
        self.assertEqual(len(passed_today.rows(NOW)), 1)

    def test_accents_match_and_a_player_can_come_back(self):
        self.run_main('add', 'Luka Doncic', '--why', 'ankle')
        self.assertIsNotNone(passed_today.refusal(NBA, NOW))
        self.run_main('remove', 'Luka Dončić')
        self.assertIsNone(passed_today.refusal(NBA, NOW))

    def test_a_queued_play_is_named_not_withdrawn(self):
        release_queue.save(passed_today.CONF, {'plays': [{'id': 'waiting', 'pick': FOOTBALL}]})
        out = self.run_main('add', 'Colby Parkinson', '--why', 'thin role')
        self.assertEqual(out['stillQueued'], ['waiting'])
        self.assertEqual(len(release_queue.load(passed_today.CONF)['plays']), 1)

    def test_an_unreadable_list_stops_nothing(self):
        passed_today.path().write_text('{')
        self.assertIsNone(passed_today.refusal(FOOTBALL, NOW))

    def test_every_admission_route_asks(self):
        scripts = Path(__file__).resolve().parents[1] / 'scripts'
        for name in ('nba_reviewed_props.py', 'football_reviewed_props.py', 'stored_ticket.py'):
            self.assertIn('passed_today.refusal(', (scripts / name).read_text(encoding='utf-8'))

    def test_a_queued_play_is_pulled_at_the_next_release_pass_and_a_posted_one_is_not(self):
        import run
        self.run_main('add', 'Colby Parkinson', '--why', 'two targets in each of his last two')
        waiting = {'league': 'NFL', 'pick': FOOTBALL}
        self.assertIn('two targets in each', run.private_release_refusal(waiting, None, NOW))
        with mock.patch.object(run, 'cfb_player_review_hold', return_value='the next check ran'):
            for posted in ({'discordSentAt': 'x'}, {'publicPath': 'x'}):
                self.assertEqual(run.private_release_refusal({**waiting, **posted}, None, NOW), 'the next check ran')
            self.assertEqual(run.private_release_refusal({'league': 'NFL', 'pick': TICKET}, None, NOW), 'the next check ran')


class PlainFacts(unittest.TestCase):
    def test_a_run_of_numbers_is_spaced_and_thousands_are_not(self):
        self.assertEqual(play_case.spaced('2,4,5 rebounds in his last 3'), '2, 4, 5 rebounds in his last 3')
        self.assertEqual(play_case.spaced('1,200 yards, 24, 29 and 21'), '1,200 yards, 24, 29 and 21')

    def test_median_is_no_longer_refused(self):
        # Owner, Dec 16: the "median" word ban is dropped; the numbers still have to come from the sources.
        review = {'why': 'A 24-minute median over his last 3.', 'case': ['2, 4 and 5 rebounds in his last 3.', '24 minutes last game.']}
        self.assertNotIn('median', play_case.refusal({'line': 5.5}, review, NOW) or '')


if __name__ == '__main__':
    unittest.main()
