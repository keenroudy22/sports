import sys,json,unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import social_learning as s
import buffer_post as b
import gates

NOW=datetime(2026,10,22,20,tzinfo=timezone.utc)


class SocialLearningTests(unittest.TestCase):
    def test_seven_day_research_hold_uses_eastern_publication_day(self):
        before = datetime(2026, 11, 20, 4, 59, tzinfo=timezone.utc)
        start = before + timedelta(minutes=1)
        end = start + timedelta(days=7)
        for key in ('research:morning:2026-11-20', 'research:numbers:2026-11-20',
                    'research:end-zone:2026-11-23', 'nba-projections-2026-11-20', 'nba-trends-2026-11-20', 'sheet:NFL:2026-11-22'):
            self.assertIsNone(s.research_trial_hold(key, before))
            self.assertTrue(s.research_trial_hold(key, start))
            self.assertEqual(b.queued_relevance_issues({'id': key, 'dueAt': gates.stamp(start)}, before),
                             [s.research_trial_hold(key, start)])
            self.assertIsNone(s.research_trial_hold(key, end))
        for key in ('receipt:day:2026-11-19', 'research:matchup:2026-11-20',
                    'research:nfl-1q-ticket:2026-11-20', 'NBA-reviewed-123', 'NFL-prop-ticket'):
            self.assertIsNone(s.research_trial_hold(key, start))

    def test_held_nba_roundup_cannot_be_rescheduled_to_make_room_for_a_play(self):
        from unittest.mock import patch
        now = datetime(2026, 11, 20, 15, tzinfo=timezone.utc)
        entry = {'id': 'nba-trends-2026-11-20', 'kind': 'buffer:research',
                 'dueAt': '2026-11-20T15:10:00Z', 'bufferPostId': 'queued'}
        snapshot = {'key': entry['id'], 'stale': '2026-11-20T22:00:00Z'}
        with patch('nba_editorial.stored', return_value=[snapshot]), patch.object(b, 'graphql') as provider:
            self.assertEqual(b.yield_optional({'posts': [entry]}, gates.when(entry['dueAt']), now, 'channel'), [])
            provider.assert_not_called()

    def test_missing_first_metrics_are_bounded_across_passes_and_failures(self):
        morning = NOW.replace(hour=8)
        entries = [dict(id=str(i), bufferPostId=str(i),
                   sentAt=gates.stamp(morning-timedelta(hours=25))) for i in range(20)]
        calls = []
        def unavailable(url, body, headers):
            calls.append(body['variables']['id'])
            return 200, b'{"data":{"post":{"metrics":[]}}}'
        book = {'posts': entries}
        for at in (morning, morning+timedelta(minutes=5), morning+timedelta(hours=6)):
            b.collect_metrics(book, at, key='t', send=unavailable, log=lambda *_: None)
        self.assertEqual(len(calls), b.quota.BUFFER_ANALYTICS_PER_DAY)
        self.assertFalse(any(e.get('metricsAt') for e in entries))
        self.assertEqual(sum(len(e.get('metricsAttempts', [])) for e in entries), len(calls))

    def test_old_unmeasured_backlog_cannot_consume_timely_first_reads(self):
        entries = [dict(id=name, bufferPostId=name, sentAt=gates.stamp(NOW-timedelta(hours=hours)))
                   for name,hours in [('backlog',180),('late',40),('fresh',25),('deadline',29)]]
        calls=[]
        def send(url,body,headers):
            calls.append(body['variables']['id'])
            return 200,b'{"data":{"post":{"metrics":[{"type":"impressions","value":100}]}}}'
        book={'posts':entries}
        from unittest.mock import patch
        with patch.object(b.quota,'BUFFER_ANALYTICS_PER_DAY',3):       # the order holds under any tight day
            self.assertEqual(b.collect_metrics(book,NOW,key='t',send=send),3)
            self.assertEqual(calls,['deadline','fresh','late'])
            self.assertEqual(b.collect_metrics(book,NOW+timedelta(minutes=10),key='t',send=send),0)
        self.assertEqual(len(calls),3)
        self.assertNotIn('metricsAt',entries[0])
        self.assertTrue(all(e['metricsHistory'][0]['at']==gates.stamp(NOW) for e in entries[1:]))

    def test_checkpoints_and_no_old_fake_backfill(self):
        e=dict(bufferPostId='p',sentAt=gates.stamp(NOW-timedelta(hours=73)),metricsAt=gates.stamp(NOW-timedelta(hours=49)))
        self.assertEqual(s.checkpoint(e,NOW),72)
        self.assertIsNone(s.checkpoint(dict(e,metricsAt=gates.stamp(NOW)),NOW))
        self.assertIsNone(s.checkpoint(e,NOW+timedelta(days=20)))

    def test_snapshots_preserve_first_read_and_repeat_at_seven_days(self):
        e=dict(id='a',bufferPostId='a',sentAt=gates.stamp(NOW-timedelta(hours=73)),
               metricsAt=gates.stamp(NOW-timedelta(hours=49)),metrics={'impressions':100})
        def send(*args):
            return 200,json.dumps({'data':{'post':{'metrics':[{'type':'impressions','value':300}]}}}).encode()
        book={'posts':[e]}
        self.assertEqual(b.collect_metrics(book,NOW,key='t',send=send),1)
        self.assertEqual(e['metricsHistory'][0]['metrics']['impressions'],100)
        self.assertEqual(e['metricsHistory'][1]['checkpointHours'],72)
        self.assertEqual(b.collect_metrics(book,NOW,key='t',send=send),0)
        self.assertEqual(b.collect_metrics(book,NOW+timedelta(hours=96),key='t',send=send),1)
        self.assertEqual(e['metricsHistory'][-1]['checkpointHours'],168)

    def test_missing_metrics_do_not_erase_prior(self):
        e=dict(id='a',bufferPostId='a',sentAt=gates.stamp(NOW-timedelta(hours=73)),
               metricsAt=gates.stamp(NOW-timedelta(hours=49)),metrics={'impressions':100})
        send=lambda *a:(200,b'{"data":{"post":{"metrics":[]}}}')
        self.assertEqual(b.collect_metrics({'posts':[e]},NOW,key='t',send=send,log=lambda *_:None),0)
        self.assertEqual(e['metrics']['impressions'],100)

    def test_mature_families_change_actual_order_not_small_samples(self):
        rows=[]
        for family,views,n in [('prep',50,8),('season',200,8),('matchup',9000,1)]:
            for i in range(n):
                rows.append(dict(id=f'research:{family}:{i}',sentAt=gates.stamp(NOW-timedelta(days=3)),
                    metricsAt=gates.stamp(NOW-timedelta(days=2)),metrics={'impressions':views}))
        order,evidence=s.research_order(['prep','matchup','season'],{'posts':rows},NOW)
        self.assertEqual(order,['season','matchup','prep'])
        self.assertNotIn('matchup',evidence)

    def test_followup_daily_budget(self):
        entries=[dict(id=str(i),bufferPostId=str(i),sentAt=gates.stamp(NOW-timedelta(hours=73)),
               metricsAt=gates.stamp(NOW-timedelta(hours=49)),metrics={'impressions':100}) for i in range(10)]
        send=lambda *a:(200,b'{"data":{"post":{"metrics":[{"type":"impressions","value":200}]}}}')
        self.assertEqual(b.collect_metrics({'posts':entries},NOW,key='t',send=send),8)
        self.assertEqual(b.collect_metrics({'posts':entries},NOW,key='t',send=send),0)

    def test_failed_reads_are_budgeted_and_first_reads_go_first(self):
        entries=[dict(id=str(i),bufferPostId=str(i),sentAt=gates.stamp(NOW-timedelta(hours=73)),
               metricsAt=gates.stamp(NOW-timedelta(hours=49)),metrics={'impressions':100}) for i in range(10)]
        entries.append(dict(id='first',bufferPostId='first',sentAt=gates.stamp(NOW-timedelta(hours=25))))
        calls=[]
        def failed(url,body,headers):
            calls.append(body['variables']['id'])
            return 500,b'temporary error'
        book={'posts':entries}
        self.assertEqual(b.collect_metrics(book,NOW,key='t',send=failed,log=lambda *_:None),0)
        self.assertEqual(calls[0],'first')
        self.assertEqual(len(calls),9, 'one first read and the eight-a-day follow-ups')
        calls.clear()
        b.collect_metrics(book,NOW,key='t',send=failed,log=lambda *_:None)
        self.assertEqual(calls,[], 'failed first reads have the same retry cooldown')

    def test_unmeasured_old_posts_do_not_retry_forever(self):
        self.assertIsNone(s.checkpoint(dict(bufferPostId='old',sentAt=gates.stamp(NOW-timedelta(days=30))),NOW))

    def test_failed_first_read_retries_after_cooldown(self):
        entry=dict(id='fresh',bufferPostId='fresh',sentAt=gates.stamp(NOW-timedelta(hours=25)))
        calls=[]
        def send(*args):
            calls.append(1)
            return 500,b'temporary error'
        for at in (NOW,NOW+timedelta(hours=1),NOW+timedelta(hours=6)):
            b.collect_metrics({'posts':[entry]},at,key='t',send=send,log=lambda *_:None)
        self.assertEqual(len(calls),2)

    def test_tickets_and_results_reserve_queue_before_optional_updates(self):
        self.assertIn('community',b.BUFFER_ESSENTIAL)
        self.assertIn('play',b.BUFFER_ESSENTIAL)
        self.assertIn('cashed',b.BUFFER_ESSENTIAL)
        self.assertNotIn('research',b.BUFFER_ESSENTIAL)
