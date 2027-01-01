"""One swipe a day for the straights on X, and the plays that still post alone (owner, Dec 21)."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import buffer_post
import desk_health
import gates
import one_swipe
import tonights_card

MORNING = datetime(2026, 12, 22, 13, 0, tzinfo=timezone.utc)      # 8:00 AM Eastern
KICK = datetime(2026, 12, 23, 0, 0, tzinfo=timezone.utc)          # 7:00 PM
PLAY = {'id': 'NBA-reviewed-1', 'league': 'NBA', 'player': 'Cam Spencer', 'kickoff': '2026-12-23T00:00:00Z'}


class OneSwipe(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def rail(self, *ids, due='2026-12-22T15:30:00Z'):
        path = self.root / 'data/rail/2026-12-22.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({'day': '2026-12-22', 'due': due, 'cards': [{'data': {'id': i}} for i in ids]}))

    def state(self, now=MORNING, posts=(), **extra):
        return one_swipe.state(dict(PLAY, **extra), KICK, {'posts': list(posts)}, now, self.root)

    def test_a_straight_waits_for_the_card_and_is_done_once_the_card_has_it(self):
        self.assertEqual(self.state(), 'waits')
        self.rail('NBA-reviewed-1')
        self.assertEqual(self.state(), 'waits')
        card = {'id': 'tonight:2026-12-22', 'bufferPostId': 'x', 'dueAt': '2026-12-22T15:40:00Z', 'swipeImages': ['a']}
        self.assertEqual(self.state(posts=[card]), 'waits')                               # queued is not posted
        self.assertIsNone(self.state(posts=[card], now=gates.when('2026-12-22T16:11:00Z')))
        card['sentAt'] = '2026-12-22T15:40:05Z'
        self.assertEqual(self.state(posts=[card]), 'carried')
        self.assertEqual(self.state(posts=[card], now=KICK - timedelta(minutes=5)), 'carried')

    def test_the_chefs_pick_and_tickets_never_wait(self):
        for extra in ({'dailyChef': True}, {'lane': 'chef_pick'}, {'legs': [1]}, {'parlayType': 'ladder'}):
            self.assertIsNone(self.state(**extra), extra)

    def test_every_straight_posts_alone_from_january_1(self):
        # Owner, Jan 1: more straights on X. Daniels (Dec 31) waited for the card and never reached X.
        kick = datetime(2027, 1, 2, 0, 0, tzinfo=timezone.utc)
        now = datetime(2027, 1, 1, 13, 0, tzinfo=timezone.utc)
        self.assertIsNone(one_swipe.state(PLAY, kick, {'posts': []}, now, self.root))
        day_before = timedelta(days=1)
        self.assertEqual(one_swipe.state(PLAY, kick - day_before, {'posts': []}, now - day_before, self.root), 'waits')

    def test_no_card_repeats_the_straights_from_january_1(self):
        import play_rail
        now = datetime(2027, 1, 1, 15, 0, tzinfo=timezone.utc)
        with mock.patch.object(play_rail, 'saved', side_effect=AssertionError('the card is retired')):
            self.assertIsNone(tonights_card.post({}, {}, {}, {'posts': []}, now))

    def test_a_play_posts_alone_when_no_card_can_carry_it(self):
        self.assertIsNone(self.state(now=MORNING + timedelta(hours=4, minutes=30)))       # 12:30, no slips saved
        self.rail('NBA-other')
        card = {'id': 'tonight:2026-12-22', 'bufferPostId': 'x'}
        self.assertIsNone(self.state(posts=[card]))                                       # came in after the card
        self.rail('NBA-reviewed-1')
        self.assertIsNone(self.state(posts=[dict(card, error='refused')]))
        self.assertEqual(self.state(posts=[card]), 'waits')                                # queued with no slips: not both
        self.assertIsNone(self.state(posts=[dict(card, sentAt='2026-12-22T15:40:05Z')]))  # it went out without its slips
        self.assertEqual(self.state(posts=[dict(card, cancelledAt='x')]), 'waits')
        self.assertIsNone(self.state(now=gates.when('2026-12-22T16:00:00Z')))             # the card never went out
        early = one_swipe.state(PLAY, MORNING + timedelta(minutes=70), {'posts': []}, MORNING, Path('/nowhere'))
        self.assertIsNone(early)                                                          # its game is too close

    def test_a_play_with_no_slip_goes_alone_before_its_quote_runs_out(self):
        # Dec 22 Mbadinga: released 9:38 AM, quote good to 11:38, held to 12:30 for a card that never came.
        expires = '2026-12-22T16:38:00Z'
        self.assertEqual(self.state(now=gates.when('2026-12-22T16:00:00Z'), expiresAt=expires), 'waits')
        self.assertIsNone(self.state(now=gates.when('2026-12-22T16:14:00Z'), expiresAt=expires))
        self.rail('NBA-reviewed-1')                     # on the card: the card carries it, quote or not
        self.assertEqual(self.state(now=gates.when('2026-12-22T15:50:00Z'), expiresAt=expires), 'waits')

    def test_the_checklist_says_where_each_posted_play_stands_on_x(self):
        import daily_checklist
        log = {'posts': [{'id': 'a', 'tweetId': '1'}, {'id': 'b', 'bufferPostId': 'q'},
                         {'id': 'c', 'bufferPostId': 'q', 'cancelledAt': 'x'}]}
        with mock.patch.object(one_swipe, 'known', return_value=(None, None)):
            self.assertEqual(daily_checklist.x_state('a', 'posted', log, MORNING), 'on X')
            self.assertEqual(daily_checklist.x_state('b', 'posted', log, MORNING), 'X queued')
            self.assertEqual(daily_checklist.x_state('c', 'posted', log, MORNING), 'NOT ON X')
            self.assertIsNone(daily_checklist.x_state('d', 'queued', log, MORNING))
        with mock.patch.object(one_swipe, 'known', return_value=(PLAY, KICK)):
            self.assertEqual(daily_checklist.x_state('d', 'posted', log, MORNING), "X waits for the day's swipe")
        with mock.patch.object(one_swipe, 'known', return_value=(PLAY, KICK)), \
                mock.patch.object(one_swipe, 'state', return_value='carried'):
            self.assertEqual(daily_checklist.x_state('d', 'posted', log, MORNING), "on X in the day's swipe")

    def test_nothing_changes_before_the_start_day(self):
        now, kick = MORNING - timedelta(days=1), KICK - timedelta(days=1)
        self.assertIsNone(one_swipe.state(PLAY, kick, {'posts': []}, now, self.root))

    def test_buffer_never_gets_a_play_the_card_carries(self):
        said = []
        with mock.patch.object(one_swipe, 'known', return_value=(PLAY, KICK)), \
                mock.patch.object(buffer_post.receipts, 'current_results_hold', return_value=None), \
                mock.patch.object(buffer_post, 'create_post') as create:
            buffer_post.schedule([(PLAY['id'], 'nba-trial', 'words', MORNING + timedelta(minutes=9), 'card')], 'ch',
                                 {'posts': []}, MORNING, log=said.append)
        create.assert_not_called()
        self.assertIn("goes on the day's swipe", said[-1])

    def test_the_health_check_does_not_call_it_late(self):
        entry = {'id': PLAY['id'], 'kind': 'buffer:nba-trial', 'dueAt': '2026-12-22T13:10:00Z',
                 'discord': {'state': 'sent', 'sentAt': '2026-12-22T13:00:00Z', 'messageId': '1'}}
        with mock.patch.object(one_swipe, 'known', return_value=(PLAY, KICK)):
            self.assertEqual(desk_health.delivery([entry], MORNING + timedelta(hours=2))['xOverdue'], 0)
            self.assertEqual(desk_health.delivery([entry], MORNING + timedelta(hours=5))['xOverdue'], 1)

    def test_hashtags_name_the_leagues_and_never_push_a_play_off(self):
        row = {'id': 'NBA-1', 'league': 'NBA', 'player': 'Cam Spencer', 'dailySelection': 'Cam Spencer OVER 4.5 assists',
               'marketType': 'player', 'odds': -110, 'book': 'DraftKings', 'direction': 'over', 'line': 4.5, 'stat': 'ast'}
        words = tonights_card.text(one_swipe.FROM, [row], {})
        self.assertTrue(words.endswith('#NBA\n\n21+ only'), words)
        self.assertNotIn('#', tonights_card.text(one_swipe.FROM - timedelta(days=1), [row], {}))
        self.assertEqual(one_swipe.tags([row, {'id': 'x', 'league': 'NFL'}]), '#NFL #NBA')


if __name__ == '__main__':
    unittest.main()
