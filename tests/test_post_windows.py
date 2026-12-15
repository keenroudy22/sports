import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import buffer_post as bp
import featured
import feed
import gates
import post_windows as W
from test_buffer_post import FakeBuffer, pick

NOW = datetime(2026, 10, 11, 10, 45, tzinfo=timezone.utc)
START = '2026-10-11T13:30:00Z'
GAME = {'id':'NFL-intl', 'league':'NFL', 'kickoff':START,
        'away':{'short':'Eagles'}, 'home':{'short':'Jaguars'}}


class WindowTests(unittest.TestCase):
    def test_primetime_late_pass_has_the_approved_fifteen_minute_deadline(self):
        game = dict(GAME, id='NFL-snf', kickoff='2026-10-12T00:20:00Z')
        now = datetime(2026, 10, 11, 23, 20, tzinfo=timezone.utc)
        p = pick('snf', game['id'], league='NFL')
        p.pop('publishedAt')
        ctx = SimpleNamespace(now=now, games={game['id']: game}, first={}, latest={})
        self.assertTrue(gates.x_window(p, ctx).ok)
        with mock.patch.object(bp.receipts, 'house_posts', return_value=[]):
            plans = bp.plan({'snf': p}, {}, ctx.games, now, {'posts': []})
        self.assertEqual(len(plans), 1)
        self.assertLessEqual(plans[0][3], gates.when(game['kickoff']) - timedelta(minutes=15))
        self.assertTrue(feed.in_window(game['kickoff'], plans[0][3], 'NFL'))

    def test_primetime_late_window_keeps_cutoff_replacement_and_kill_switch(self):
        kickoff = '2026-10-12T00:20:00Z'
        now = datetime(2026, 10, 11, 23, 20, tzinfo=timezone.utc)
        self.assertFalse(W.reachable('NFL', kickoff, now, replacement=True))
        self.assertFalse(W.reachable('NFL', kickoff, datetime(2026, 10, 11, 23, 46, tzinfo=timezone.utc)))
        self.assertFalse(W.reachable('CFB', kickoff, now))
        self.assertTrue(feed.in_window(kickoff, datetime(2026, 10, 12, 0, 5, tzinfo=timezone.utc), 'NFL'))
        self.assertFalse(feed.in_window(kickoff, datetime(2026, 10, 12, 0, 5, 1, tzinfo=timezone.utc), 'NFL'))
        with mock.patch.dict('os.environ', {'KEENROUDY_LATE_PRIMETIME_WINDOW': '0'}):
            self.assertFalse(W.reachable('NFL', kickoff, now))

    def test_1145_recheck_can_admit_a_one_pm_play_to_the_next_free_slot(self):
        kickoff = '2026-10-18T17:00:00Z'
        now = datetime(2026, 10, 18, 15, 43, tzinfo=timezone.utc)
        self.assertEqual(W.delivery_ready(now), datetime(2026, 10, 18, 16, 20, tzinfo=timezone.utc))
        self.assertTrue(W.reachable('NFL', kickoff, now))
        self.assertFalse(W.reachable('CFB', kickoff, now))
        self.assertFalse(W.reachable('NFL', kickoff, now, replacement=True))

    def test_international_best_bet_and_ticket_have_the_eight_thirty_window(self):
        p=pick('intl', 'NFL-intl', league='NFL', title='Eagles at Jaguars over 48.5', line=48.5)
        with mock.patch.object(bp.receipts, 'house_posts', return_value=[]):
            plans=bp.plan({'intl':p},{'intl':p},{'NFL-intl':GAME},NOW,{'posts':[]})
        self.assertEqual(plans[0][3], datetime(2026,10,11,12,30,tzinfo=timezone.utc) + W.jitter('intl'))
        self.assertTrue(feed.in_window(START, plans[0][3], 'NFL'))
        self.assertTrue(gates.x_window(p,SimpleNamespace(now=NOW,games={'NFL-intl':GAME},first={},latest={})).ok)
        self.assertTrue(featured.todays_plays({'intl':p},{}, {'NFL-intl':GAME},NOW.astimezone(gates.EASTERN).date(),NOW))
        ticket=dict(p, id='ticket', legs=[{'title':'leg'}], parlayType='longshot')
        self.assertTrue(gates.x_window(ticket,SimpleNamespace(now=NOW,games={'NFL-intl':GAME},first={},latest={})).ok)

    def test_unreachable_window_is_refused_at_admission_and_named_in_the_plan(self):
        p=pick('intl','NFL-intl',league='NFL')
        p.pop('publishedAt')  # a new candidate is not eligible for late-card recovery
        late=datetime(2026,10,11,12,44,tzinfo=timezone.utc)
        ctx=SimpleNamespace(now=late,games={'NFL-intl':GAME},first={},latest={})
        self.assertFalse(gates.x_window(p,ctx).ok)
        self.assertEqual(featured.todays_plays({'intl':p},{},ctx.games,late.astimezone(gates.EASTERN).date(),late),[])
        refused=[]
        with mock.patch.object(bp.receipts,'house_posts',return_value=[]):
            self.assertEqual(bp.plan({'intl':p},{},ctx.games,late,{'posts':[]},refused=refused),[])
        self.assertIn(('intl',['has no X window']),refused)
        for kind in ('favorite','propLean','modelLean','longshot','ladder'):
            if kind in gates.RULES:
                self.assertIn(gates.x_window,gates.RULES[kind])

    def test_late_admission_needs_a_real_discord_first_slot(self):
        p=pick('intl','NFL-intl',league='NFL')
        late=datetime(2026,10,11,12,25,tzinfo=timezone.utc)
        ctx=SimpleNamespace(now=late,games={'NFL-intl':GAME},first={},latest={})
        self.assertEqual(bp.discord_first_due(late), datetime(2026,10,11,13,0,tzinfo=timezone.utc))
        self.assertFalse(gates.x_window(p,ctx).ok)
        refused=[]
        with mock.patch.object(bp.receipts,'house_posts',return_value=[]):
            self.assertEqual(bp.plan({'intl':p},{},ctx.games,late,{'posts':[]},refused=refused),[])
        self.assertIn(('intl',['has no X window']),refused)

    def test_a_chosen_play_whose_card_was_late_reenters_the_next_free_slot(self):
        game = dict(GAME, id='NFL-one', kickoff='2026-10-11T17:00:00Z')
        p = pick('late-card', 'NFL-one', league='NFL')
        now = datetime(2026, 10, 11, 16, 0, 51, tzinfo=timezone.utc)
        refused = []
        with mock.patch.object(bp.receipts, 'house_posts', return_value=[]):
            plans = bp.plan({p['id']: p}, {}, {game['id']: game}, now, {'posts': []}, refused=refused)
        self.assertEqual(len(plans), 1)
        self.assertEqual(plans[0][3], datetime(2026, 10, 11, 16, 11, tzinfo=timezone.utc))
        self.assertEqual(refused, [])
        self.assertEqual(bp.chosen_not_posted({p['id']: p}, {}, {game['id']: game}, {'posts': []}, now), [p['id']])
        logged = {'posts': [{'id': p['id'], 'bufferPostId': 'queued'}]}
        self.assertEqual(bp.chosen_not_posted({p['id']: p}, {}, {game['id']: game}, logged, now), [])

    def test_third_international_play_cannot_enter_a_two_slot_window(self):
        p=pick('third','NFL-intl',league='NFL')
        first={str(i):dict(p,id=str(i)) for i in range(2)}
        ctx=SimpleNamespace(now=NOW,games={'NFL-intl':GAME},first=first,latest={})
        self.assertFalse(gates.x_window(p,ctx).ok)

    def test_buffer_results_are_essential_and_tenth_slot_stays_free(self):
        book={'posts':[{'id':str(i),'bufferPostId':str(i),'dueAt':(NOW+timedelta(hours=3)).isoformat()} for i in range(7)]}
        plans=[('optional','research','Research',NOW+timedelta(minutes=5),None),
               ('win','cashed','Win',NOW+timedelta(minutes=10),None),
               ('play','play','Play',NOW+timedelta(minutes=20),None)]
        with mock.patch.object(bp,'quote_tweet_id',return_value='1234567890123456789'), \
                mock.patch.object(bp,'discord_confirmed',return_value=True):
            bp.schedule(plans,'x',book,NOW,key='test',send=FakeBuffer(),log=lambda *_:None)
        self.assertEqual([p['id'] for p in book['posts'][7:]],['win','play'])
        self.assertEqual(len(book['posts']),9)

    def test_normal_games_post_at_nine_thirty_and_early_games_at_eight_thirty(self):
        self.assertEqual(W.target('NFL','2026-10-11T17:00:00Z'), datetime(2026,10,11,13,30,tzinfo=timezone.utc))
        self.assertEqual(W.target('CFB','2026-10-10T23:00:00Z'), datetime(2026,10,10,13,30,tzinfo=timezone.utc))
        self.assertEqual(W.target('CFB', START), datetime(2026,10,11,12,30,tzinfo=timezone.utc))

    def test_night_games_target_the_morning_of_game_day(self):
        self.assertEqual(W.target('NFL', '2026-10-09T00:15:00Z'), datetime(2026, 10, 8, 13, 30, tzinfo=timezone.utc))
        self.assertEqual(W.target('CFB', '2026-10-11T01:00:00Z'), datetime(2026, 10, 10, 13, 30, tzinfo=timezone.utc))

    def test_nine_weekend_posts_jitter_but_keep_safe_gaps_and_deadlines(self):
        kickoff = '2026-10-11T23:00:00Z'
        game = dict(GAME, id='NFL-late', kickoff=kickoff)
        first = {f'p{i}': pick(f'p{i}', 'NFL-late', league='NFL', title=f'Player {i} over 49.5 yards') for i in range(9)}
        with mock.patch.object(bp.receipts, 'house_posts', return_value=[]), \
             mock.patch.object(featured, 'of_day', return_value=None):
            plans = bp.plan(first, {}, {'NFL-late': game}, datetime(2026, 10, 11, 12, 0, tzinfo=timezone.utc), {'posts': []})
        self.assertEqual(len(plans), 9)
        due = [row[3] for row in plans]
        self.assertTrue(all(b - a >= timedelta(minutes=10) for a, b in zip(due, due[1:])))   # plays ten minutes apart (Nov 30)
        self.assertTrue(all(at <= datetime(2026, 10, 11, 22, 15, tzinfo=timezone.utc) for at in due))
        self.assertTrue(all(at >= datetime(2026, 10, 11, 13, 0, tzinfo=timezone.utc) for at in due))


if __name__=='__main__': unittest.main()
