import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import desk_health as H

NOW = datetime(2026, 10, 5, 14, 0, tzinfo=timezone.utc)


class DeskHealthTests(unittest.TestCase):
    def test_actual_x_image_receipt_accepts_status_id_aliases_only(self):
        tweet = '2121967747827482974'
        post = {'sentAt': NOW.isoformat(), 'card': True, 'tweetId': tweet,
                'link': f'https://twitter.com/keenkooks/status/{tweet}',
                'mediaReceipt': {'state': 'attached',
                    'postUrl': f'https://x.com/1753110091912413184/status/{tweet}'}}
        self.assertEqual(H.delivery([post], NOW)['xMediaUnverified'], 0)
        for bad in ('https://x.com/keenkooks/status/2121967747827482975',
                    f'https://x.com.evil.invalid/keenkooks/status/{tweet}', None):
            post['mediaReceipt']['postUrl'] = bad
            self.assertEqual(H.delivery([post], NOW)['xMediaUnverified'], 1)

    def test_seven_day_plan_is_eastern_deduplicated_and_not_a_pick(self):
        game={'id':'a','league':'CFB','kickoff':'2026-10-06T01:00:00Z'}
        plan=H.opportunity_plan({'games':[game,game,dict(game,id='b')]},
                                {'leagues':{'NBA':{'games':[dict(game,id='nba')]}}},NOW)
        self.assertEqual(len(plan),7)
        self.assertEqual(plan[0]['day'],'2026-10-05')
        self.assertEqual(plan[0]['storedUpcomingGames'],{'CFB':2,'NBA':1})
        self.assertTrue(plan[0]['climbResearchWindow'])
        self.assertEqual(plan[-1]['storedUpcomingGames'],{})

    def test_basketball_originals_require_direct_receipts_even_with_a_recap(self):
        def play(pick_id, minutes=40):
            return {'id': pick_id, 'publishedAt': (NOW-timedelta(minutes=minutes)).isoformat(),
                    'kickoff': (NOW-timedelta(minutes=5)).isoformat(), 'result': 'win'}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            posts = [
                {'id': 'receipt:day:2026-10-05', 'sentAt': NOW.isoformat(), 'resultPickIds': ['missing']},
                {'id': 'confirmed', 'kind': 'buffer:nba-trial', 'nbaPick': True,
                 'discord': {'state': 'sent', 'sentAt': NOW.isoformat()}},
                {'id': 'wrong-kind', 'kind': 'buffer:play', 'sentAt': NOW.isoformat()},
                {'id': 'college', 'kind': 'buffer:cbb-pick', 'cbbPick': True, 'sentAt': NOW.isoformat()},
                {'id': 'college-unmarked', 'kind': 'buffer:cbb-pick', 'sentAt': NOW.isoformat()},
            ]
            with mock.patch('nba_trial_runtime.public_rows', return_value=[
                    play('missing'), play('confirmed'), play('wrong-kind'), play('new', 10)]), \
                 mock.patch('cbb_picks.public_rows', return_value=[play('college'), play('college-unmarked')]):
                result = H.summary(root, root/'private', root, NOW, {'posts': posts})
            self.assertEqual(set(result['basketballMissingOriginals']), {'missing', 'confirmed', 'wrong-kind', 'new', 'college', 'college-unmarked'})
            self.assertEqual(result['basketballMissingOriginals']['missing']['state'], 'expired')
            self.assertFalse(result['basketballMissingOriginals']['missing']['recoveryAllowed'])
            self.assertIn('never publish retrospectively', result['basketballMissingOriginals']['missing']['reason'])
            self.assertTrue(result['basketballMissingOriginals']['confirmed']['publicDiscordConfirmed'])
            self.assertIn('basketball-originals-unconfirmed', {i['code'] for i in result['issues']})

    def test_private_delayed_admission_is_not_reported_as_zero_delivery_work(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);self.fixture(root)
            self.write(root,'private/pending/play-releases.json',{'plays':[
                {'id':'held','admittedAt':(NOW-timedelta(hours=1)).isoformat(),'bufferRetryAt':(NOW+timedelta(hours=1)).isoformat()},
                {'id':'public','publicPath':'research/x.json','admittedAt':(NOW-timedelta(hours=1)).isoformat()}]})
            result=H.summary(root,root/'private',root,NOW)
            self.assertEqual(result['privateReleases']['waiting'],1)
            self.assertEqual(result['privateReleases']['delayed'],1)
            self.assertIn('private-release-delayed',{r['code'] for r in result['issues']})
            self.assertIn('These are not published bets',H.markdown(result))

    def test_safety_held_private_admission_is_visible_but_not_called_delayed(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);self.fixture(root)
            self.write(root,'private/pending/play-releases.json',{'plays':[
                {'id':'guarded','admittedAt':(NOW-timedelta(hours=1)).isoformat(),
                 'held':True,'holdReason':'caption guard'}]})
            result=H.summary(root,root/'private',root,NOW)
            self.assertEqual(result['privateReleases']['waiting'],0)
            self.assertEqual(result['privateReleases']['delayed'],0)
            self.assertEqual(result['privateReleases']['safetyHeld'],1)
            self.assertNotIn('private-release-delayed',{r['code'] for r in result['issues']})
            self.assertIn('safety-held 1',H.markdown(result))

    def test_full_season_slate_above_private_limit_keeps_nearby_price_checks(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            slate = root / 'site/data/slate.json'
            self.write(root, 'site/data/slate.json', {
                'updatedAt': '2026-10-05T13:00:00Z',
                'games': [{'id': 'NFL-nearby', 'league': 'NFL', 'state': 'pre',
                           'kickoff': '2026-10-05T17:00:00Z'}],
                'storedForecasts': ' ' * H.JSON_LIMIT})
            self.assertGreater(slate.stat().st_size, H.JSON_LIMIT)
            self.assertEqual(H.read(slate), {}, 'Other readers keep their original bound')
            data = H.summary(root, root / 'private', root, NOW)
            schedule = next(row for row in data['sources'] if row['name'] == 'Football schedule')
            self.assertEqual(schedule['state'], 'fresh')
            codes = {row['code'] for row in data['issues']}
            self.assertNotIn('source-Football schedule', codes)
            self.assertIn('source-NFL multi-book prices', codes)
            self.assertIn('source-Injury context', codes)
            self.assertIn('source-Sharp prop capture', codes)
            # Oversized/malformed inputs still fail closed, with bounded reads.
            with mock.patch.object(H, 'SLATE_LIMIT', slate.stat().st_size - 1):
                data = H.summary(root, root / 'private', root, NOW)
            self.assertIn('source-Football schedule', {row['code'] for row in data['issues']})
            slate.write_text('{bad json')
            self.assertEqual(H.read(slate, max_bytes=H.SLATE_LIMIT), {})

    def test_enabled_is_not_used_and_failed_review_is_not_green(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            self.write(root, 'private/status.json', {'outcome': 'ok', 'finishedAt': NOW.isoformat(),
                       'llm': {'used': True, 'calls': {'calls': 0, 'failures': 0}}})
            self.write(root, 'review-routing-2026-10-05.json', {'engine': 'local',
                       'localCalls': {'calls': 1, 'failures': 1}})
            data = H.summary(root, root / 'private', root, NOW)
            self.assertTrue(data['localModel']['enabledLastRun'])
            self.assertFalse(data['localModel']['usedLastRun'])
            self.assertIn('weekly-summary-failed', {r['code'] for r in data['issues']})
            self.write(root, 'review-routing-2026-10-05.json', {'engine': 'local',
                       'summaryAvailable': True, 'localCalls': {'calls': 1, 'failures': 0}})
            self.assertNotIn('weekly-summary-failed', {r['code'] for r in H.summary(root, root / 'private', root, NOW)['issues']})

    def test_free_plan_eighty_percent_alerts_from_verified_and_counted_usage(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            self.write(root, 'data/odds/status.json', {'usage': {'at': NOW.isoformat(), 'used': 401, 'remaining': 99}})
            quota_path = root / 'work/quota/buffer.jsonl'
            quota_path.parent.mkdir(parents=True)
            quota_path.write_text(''.join(json.dumps({'at': NOW.isoformat(), 'month': '2026-10',
                                   'provider': 'buffer', 'count': 1}) + '\n' for _ in range(2400)))
            codes = {row['code'] for row in H.summary(root, root / 'private', root, NOW)['issues']}
            self.assertIn('odds-eighty-percent', codes)
            self.assertIn('buffer-api-pace', codes)
    def test_pace_warning_and_official_delivery_count_head_the_report(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            self.write(root, 'private/status.json', {'outcome': 'ok', 'finishedAt': NOW.isoformat(),
                       'x': {'officialUnscheduled': 2}})
            data = H.summary(root, root / 'private', root, NOW)
            self.assertNotIn('odds-pace', {r['code'] for r in data['issues']}, 'elapsed-month extrapolation exaggerates a capped plan')
            self.assertLessEqual(data['oddsBudget']['projectedMonth'], 476)
            self.assertTrue(H.markdown(data).startswith('Official plays not scheduled: 2'))

    def test_chosen_without_a_delivery_receipt_is_an_outcome_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            self.write(root, 'private/status.json', {'outcome': 'ok', 'finishedAt': NOW.isoformat(),
                       'x': {'chosenNotPosted': 1}})
            data = H.summary(root, root / 'private', root, NOW)
            self.assertEqual(data['chosenNotPosted'], 1)
            self.assertIn('chosen-not-posted', {row['code'] for row in data['issues']})

    def test_result_speed_counts_minutes_from_the_first_verified_final(self):
        record = {'picks': [
            {'id': 'win', 'posted': True, 'result': 'win', 'settledAt': '2026-10-05T13:00:00Z'},
            {'id': 'near', 'posted': True, 'result': 'loss', 'market': 'recYds', 'line': 49.5,
             'actualValue': 47, 'settledAt': '2026-10-05T13:05:00Z'},
            {'id': 'not-near', 'posted': True, 'result': 'loss', 'marketType': 'total', 'line': 48.5,
             'actualValue': 42, 'settledAt': '2026-10-05T13:05:00Z'}]}
        posts = [{'id': 'cashed:win', 'sentAt': '2026-10-05T13:22:00Z'},
                 {'id': 'burnt:near', 'sentAt': '2026-10-05T13:40:00Z'}]
        result = H.result_timeliness(record, posts, NOW)
        self.assertEqual((result['eligible'], result['posted'], result['within30Minutes'],
                          result['over30Minutes'], result['missing']), (2, 2, 1, 1, 0))
        self.assertEqual(result['maxMinutesFromFinalToPost'], 35.0)

    def test_missing_recent_result_post_is_an_outcome_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            self.write(root, 'site/data/app/record.json', {'picks': [
                {'id': 'missing', 'posted': True, 'result': 'win', 'settledAt': '2026-10-05T13:45:00Z'}]})
            self.write(root, 'data/x-posted.json', {'posts': [
                {'id': 'missing', 'kind': 'buffer:play', 'sentAt': '2026-10-05T12:00:00Z',
                 'tweetId': '1234567890123456789'}]})
            data = H.summary(root, root / 'private', root, NOW)
            self.assertEqual(data['resultTimeliness']['missing'], 1)
            self.assertIn('result-post-missing', {row['code'] for row in data['issues']})

    def test_missing_original_x_receipt_is_a_quote_blocker_not_a_false_result_retry(self):
        record = {'picks': [
            {'id': 'never-on-x', 'posted': True, 'result': 'win',
             'settledAt': '2026-10-05T13:45:00Z'}]}
        result = H.result_timeliness(record, [], NOW)
        self.assertEqual(result['missing'], 0)
        self.assertEqual(result['quoteBlockedIds'], ['never-on-x'])

    def test_future_result_post_is_queued_not_missing(self):
        record = {'picks': [
            {'id': 'ladder', 'posted': True, 'result': 'win',
             'settledAt': '2026-10-05T13:00:00Z'}]}
        posts = [{'id': 'cashed:ladder', 'bufferPostId': 'scheduled',
                  'dueAt': '2026-10-05T14:15:00Z'}]
        result = H.result_timeliness(record, posts, NOW)
        self.assertEqual(result['pendingScheduled'], 1)
        self.assertEqual(result['missing'], 0)

    def test_overdue_result_post_becomes_missing(self):
        record = {'picks': [
            {'id': 'win', 'posted': True, 'result': 'win',
             'settledAt': '2026-10-05T12:00:00Z'}]}
        posts = [{'id': 'cashed:win', 'bufferPostId': 'stuck',
                  'dueAt': '2026-10-05T13:30:00Z'}]
        result = H.result_timeliness(record, posts, NOW)
        self.assertEqual(result['pendingScheduled'], 0)
        self.assertEqual(result['missing'], 1)

    def test_complete_daily_recap_counts_without_duplicate_individual_final(self):
        record = {'picks': [
            {'id': 'win', 'posted': True, 'result': 'win',
             'settledAt': '2026-10-05T12:00:00Z'}]}
        posts = [
            {'id': 'win', 'sentAt': '2026-10-05T10:00:00Z', 'tweetId': '1'},
            {'id': 'receipt:day:2026-10-05', 'sentAt': '2026-10-05T14:00:00Z',
             'tweetId': '2', 'resultPickIds': ['win']}]
        result = H.result_timeliness(record, posts, NOW)
        self.assertEqual(result['posted'], 1)
        self.assertEqual(result['missing'], 0)
        self.assertEqual(result['maxMinutesFromFinalToPost'], 120.0)

    def test_basketball_individual_finals_measure_only_matching_confirmed_results(self):
        import cbb_picks
        import nba_results

        def pick(id, result='win', actual=8):
            return dict(id=id, posted=True, result=result, actual=actual, settledAt='2026-10-05T13:00:00Z')

        def original(id):
            return dict(id=id, tweetId='1234567890123456789', sentAt='2026-10-05T11:00:00Z')

        timely, late, lost = pick('NBA-good'), pick('NBA-late','void',None), pick('NBA-lost','loss',3)
        queued, blocked = pick('CBB-queued','push'), pick('CBB-blocked')
        posts = [original(p['id']) for p in (timely, late, lost, queued)]
        posts += [
            dict(original(nba_results.key(timely)), sentAt='2026-10-05T13:30:00Z'),
            dict(original(nba_results.key(late)), sentAt='2026-10-05T13:40:00Z'),
            dict(original(nba_results.key(lost)), sentAt='2026-10-05T13:20:00Z', deletedAt='2026-10-05T13:22:00Z'),
            dict(original(nba_results.key(dict(lost, actual=4))), sentAt='2026-10-05T13:20:00Z'),
            dict(id=cbb_picks.result_key(queued), bufferPostId='scheduled', dueAt='2026-10-05T14:07:00Z'),
            dict(original('receipt:day:2026-10-05'), sentAt='2026-10-05T13:25:00Z', resultPickIds=[lost['id'], blocked['id']]),
        ]
        record = {'nbaPicks': [timely, late, lost], 'cbbPicks': [queued, blocked]}
        nba, cbb = (H.basketball_final_timeliness(record, posts, NOW)[league] for league in ('NBA','CBB'))
        self.assertEqual((nba['within30Minutes'], nba['over30Minutes'], nba['missing']), (1,1,1))
        self.assertEqual((cbb['pendingScheduled'], cbb['quoteBlocked'], cbb['missing']), (1,1,0))
        self.assertEqual(H.basketball_final_timeliness({}, [], NOW)['NBA']['state'], 'unknown')

    def write(self, root, name, value):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def fixture(self, root):
        self.write(root, 'private/status.json', {'outcome': 'ok', 'finishedAt': '2026-10-05T12:33:00Z',
                   'published': 0,
                   'llm': {'used': True, 'calls': {'calls': 2, 'failures': 0}}, 'localEditor': {'stories': 3}})
        self.write(root, 'site/data/slate.json', {'updatedAt': '2026-10-05T13:00:00Z', 'games': []})
        self.write(root, 'site/data/sports.json', {'updatedAt': '2026-10-05T13:00:00Z', 'leagues': {}})
        self.write(root, 'data/odds/status.json', {'usage': {'at': '2026-10-05T13:00:00Z', 'used': 158, 'remaining': 342}})

    def test_cached_summary_is_private_and_makes_no_network_or_model_call(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            self.write(root, 'data/x-posted.json', {'secret': 'never expose', 'posts': [
                {'id': 'bad', 'dueAt': '2026-10-05T13:00:00Z', 'error': 'https://secret-webhook/private-token',
                 'text': 'private body', 'discord': {'state': 'failed', 'error': 'another secret'}}]})
            with mock.patch('urllib.request.urlopen', side_effect=AssertionError('no network')):
                summary = H.summary(root, root / 'private', root, NOW)
            self.assertEqual(summary['localModel']['calls'], 2)
            self.assertEqual(summary['oddsBudget']['remaining'], 342)
            self.assertEqual(summary['deliveriesLast48h']['xFailed'], 1)
            self.assertEqual(summary['deliveriesLast48h']['discordFailed'], 1)
            for secret in ('private-token', 'private body', 'another secret', 'never expose'):
                self.assertNotIn(secret, json.dumps(summary) + H.markdown(summary))

    def test_missing_expected_run_and_active_slate_prices_get_actionable_checks(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            self.write(root, 'private/status.json', {'outcome': 'ok', 'finishedAt': '2026-10-05T10:50:00Z'})
            self.write(root, 'site/data/slate.json', {'updatedAt': '2026-10-05T13:00:00Z', 'games': [
                {'league': 'NFL', 'state': 'pre', 'kickoff': '2026-10-05T17:00:00Z'}]})
            result = H.summary(root, root / 'private', root, NOW)
            codes = {r['code'] for r in result['issues']}
            self.assertIn('desk-late', codes)
            self.assertIn('source-NFL multi-book prices', codes)
            self.assertNotIn('source-CFB multi-book prices', codes, 'off-slate old odds are not an urgent failure')

    def test_public_data_budget_warning_is_alerted_without_calling_publish_failed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            app = root / 'site/data/app'
            app.mkdir(parents=True)
            (app / 'today.json').write_bytes(b'x' * 327681)
            result = H.summary(root, root / 'private', root, NOW)
            codes = {row['code'] for row in result['issues']}
            self.assertIn('payload-budget', codes)
            self.assertNotIn('publish-failed', codes)
            messages = [row['message'] for row in result['issues'] if row['code'] == 'payload-budget']
            self.assertTrue(any('site/data/app/today.json' in message for message in messages))

    def test_hosted_shell_budget_failure_is_surfaced_by_name(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            (root / 'site/data/app').mkdir(parents=True)
            with mock.patch.object(H.payload_budget, 'check', return_value={
                    'warnings': [], 'issues': ['shell-gzip:95000>94208']}):
                result = H.summary(root, root / 'private', root, NOW)
            problem = next(row for row in result['issues'] if row['code'] == 'payload-budget-hosted-shell')
            self.assertIn('site/index.html + site/app.css + site/app.js', problem['message'])
            self.assertIn('next deployment would stop', problem['message'])

    def test_old_cancelled_and_future_posts_do_not_become_delivery_failures(self):
        posts = [
            {'dueAt': '2026-10-05T13:00:00Z', 'cancelledAt': '2026-10-05T12:00:00Z', 'precheck': {'result': 'withheld'}},
            {'dueAt': '2026-10-05T16:00:00Z', 'bufferPostId': 'pending', 'discord': {'state': 'pending', 'readyAt': '2026-10-05T15:45:00Z'}},
            {'dueAt': '2026-09-28T13:00:00Z', 'error': 'old'},
            {'dueAt': '2026-10-05T13:00:00Z', 'sentAt': '2026-10-05T13:01:00Z', 'discord': {'state': 'pending'}}]
        result = H.delivery(posts, NOW)
        self.assertEqual((result['xOverdue'], result['xFailed'], result['queued'], result['withheld']), (0, 0, 1, 1))
        self.assertEqual(result['discordOverdue'], 1)

    def test_discord_released_play_without_buffer_due_time_is_not_invisible(self):
        post={'kind':'buffer:play','link':'https://x.com/keenkooks/status/123','tweetId':'123',
              'discord':{'state':'sent','sentAt':'2026-10-05T13:00Z','messageId':'456'}}
        result=H.delivery([post],NOW)
        self.assertEqual(result['xOverdue'],1)
        self.assertEqual(result['discordConfirmed'],1)
        self.assertEqual(result['xConfirmed'],0)
        post['sentAt']='2026-10-05T13:45Z'
        result=H.delivery([post],NOW)
        self.assertEqual(result['xOverdue'],0)
        self.assertEqual(result['xConfirmed'],1)
        self.assertEqual(H.delivery([dict(post,cancelledAt='2026-10-05T13:10Z')],NOW)['xConfirmed'],0)
        self.assertEqual(H.delivery([{'kind':'buffer:research','discord':post['discord']}],NOW)['xOverdue'],0)

    def test_held_caption_is_deduplicated_and_cleared_after_queueing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            line = '[10:00:00] buffer: research:end-zone:2026-10-05 held back, its text fails the post check: 352 characters\n'
            (root / 'run-2026-10-05.log').write_text(line * 2)
            self.assertEqual(H.held_captions(root, '2026-10-05', []), 1)
            self.assertEqual(H.held_captions(root, '2026-10-05', [{'id': 'research:end-zone:2026-10-05', 'bufferPostId': 'queued'}]), 0)

    def test_missing_pilot_is_not_claimed_delivered_and_uncertain_pilot_stops(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            data = H.summary(root, root / 'private', root, NOW)
            self.assertEqual(data['livePilot']['state'], 'not-exercised')
            self.assertNotIn('odds-pace', {r['code'] for r in data['issues']})
            self.write(root, 'private/live-progress.json', {'attempts': [{'state': 'sending', 'text': 'secret'}]})
            data = H.summary(root, root / 'private', root, NOW)
            self.assertEqual(data['livePilot']['state'], 'review-required')
            self.assertIn('pilot-review', {r['code'] for r in data['issues']})

    def test_future_time_and_unverified_budget_are_not_fresh_or_free_credit(self):
        self.assertEqual(H.source('test', '2026-10-06T14:00:00Z', NOW, 4)['state'], 'invalid')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            self.write(root, 'data/odds/status.json', {'usage': {'used': 20, 'remaining': 10000}})
            data = H.summary(root, root / 'private', root, NOW)
            self.assertFalse(data['oddsBudget']['verifiedFromStoredSnapshot'])
            self.assertIsNone(data['oddsBudget']['remaining'])

    def test_monitor_uses_two_observations_then_only_changes_and_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'health.json'
            data = {'checkedAt': '2026-10-05T14:00:00Z', 'issues': [{'code': 'x-overdue', 'message': 'X delivery is overdue.'}]}
            sent = []
            self.assertEqual(H.monitor(data, path, sent.append), 'quiet')
            self.assertEqual(H.monitor(data, path, sent.append), 'changed')
            self.assertEqual(H.monitor(data, path, sent.append), 'quiet')
            self.assertEqual(len(sent), 1)
            self.assertEqual(H.monitor(dict(data, issues=[]), path, sent.append), 'changed')
            self.assertIn('recovered', sent[-1])
            self.assertEqual(H.monitor(dict(data, issues=[]), path, sent.append), 'quiet')

    def test_html_is_escaped_allowlisted_and_has_no_network_or_script_surface(self):
        from html.parser import HTMLParser

        class Inspect(HTMLParser):
            def __init__(self):
                super().__init__()
                self.tags, self.network = [], []

            def handle_starttag(self, tag, attrs):
                self.tags.append(tag)
                self.network += [(key, value) for key, value in attrs
                                 if key in ('href', 'src', 'srcset', 'action') or key.startswith('on')]

        data = {'checkedAt': '<script>alert(1)</script>',
                'issues': [{'code': 'test', 'message': '<img src=x onerror=alert(1)>'}],
                'sources': [{'name': '<iframe src=x>', 'state': 'stale', 'observedAt': '2026-10-05T13:00:00Z',
                             'ageMinutes': 60, 'requiredNow': True}],
                'postBody': 'private body never copied', 'webhook': 'private token never copied'}
        page = H.html_report(data)
        parsed = Inspect()
        parsed.feed(page)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', page)
        self.assertIn('&lt;img src=x onerror=alert(1)&gt;', page)
        self.assertNotIn('script', parsed.tags)
        self.assertNotIn('iframe', parsed.tags)
        self.assertFalse(parsed.network)
        self.assertIn("default-src 'none'", page)
        self.assertNotIn('private body never copied', page)
        self.assertNotIn('private token never copied', page)
        self.assertNotIn('http-equiv="refresh"', page)

    def test_monitor_saves_owner_only_html_next_to_private_json_not_public_site(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            data = H.summary(root, root / 'private', root, NOW)
            before = {p: p.read_bytes() for p in (root / 'site').rglob('*') if p.is_file()}
            path = root / 'private/desk-health.json'
            with mock.patch('urllib.request.urlopen', side_effect=AssertionError('no network')):
                self.assertEqual(H.monitor(data, path, mock.Mock()), 'quiet')
            page = path.with_suffix('.html')
            self.assertTrue(page.exists())
            self.assertEqual(page.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            rendered = page.read_text()
            for required in ('2026-10-05T14:00:00Z', 'Football schedule', 'X queued', 'Homepage stories', 'not-exercised'):
                self.assertIn(required, rendered)
            self.assertEqual(before, {p: p.read_bytes() for p in (root / 'site').rglob('*') if p.is_file()})
            self.assertFalse(list(root.rglob('*.tmp')))

    def test_precheck_runs_cached_monitor_even_without_due_plays_and_skips_dry_run(self):
        import run
        from types import SimpleNamespace
        with mock.patch.object(H, 'summary', return_value={'issues': []}) as build, \
                mock.patch.object(H, 'monitor') as monitor, \
                mock.patch('publication_supervisor.supervise', return_value={}) as site, \
                mock.patch('publication_supervisor.refresh_if_late', return_value=None) as refresh, \
                mock.patch('x_post.load_log', return_value={'posts': []}), \
                mock.patch('urllib.request.urlopen', side_effect=AssertionError('no source request')):
            args = SimpleNamespace(now=NOW.isoformat(), dry_run=False)
            self.assertEqual(run.precheck(args), 0)
            site.assert_not_called()        # a replayed clock never writes the live site state or asks GitHub for a run
            refresh.assert_not_called()
            self.assertEqual(run.precheck(SimpleNamespace(now=None, dry_run=False)), 0)
            site.assert_called_once()
            refresh.assert_called_once()
            build.reset_mock(); monitor.reset_mock()
            self.assertEqual(run.precheck(args), 0)
            build.assert_called_once()
            monitor.assert_called_once()
            args.dry_run = True
            self.assertEqual(run.precheck(args), 0)
            self.assertEqual(monitor.call_count, 1)

    def evidence(self, now=NOW):
        return {'checkedAt': H.gates.stamp(now), 'mode': 'private-cached-only', 'issues': [],
                'desk': {'outcome': 'ok', 'selection': 'no-new-play'},
                'deliveryLogState': 'available',
                'sources': [H.source(name, H.gates.stamp(now), now, limit / 60,
                                     name in ('Football schedule', 'Multi-sport snapshots'))
                            for name, limit in H.SOURCE_LIMITS.items()],
                'deliveriesLast48h': {key: 0 for key in H.DELIVERY_FIELDS}}

    def test_reliability_required_unknowns_count_optional_sources_do_not(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'desk-health-reliability.json'
            data = self.evidence()
            injury = next(row for row in data['sources'] if row['name'] == 'Injury context')
            injury.update(requiredNow=True, state='unknown')
            with mock.patch('urllib.request.urlopen', side_effect=AssertionError('no network')), \
                    mock.patch('subprocess.run', side_effect=AssertionError('no model/process')):
                result = H.record_reliability(data, path, NOW)
            self.assertEqual((result['fresh'], result['eligibleSourceChecks'], result['freshPercent']), (2, 3, 66.67))
            day = result['days'][0]
            self.assertEqual((day['unknown'], day['failed'], day['notRequired']), (1, 0, 10))
            self.assertEqual(day['latestSelection'], 'no-new-play')
            self.assertEqual(day['desk']['ok'], 1)
            self.assertEqual(result['readiness'], 'not-assessed')
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_reliability_first_actual_sample_per_window_and_missing_window_coverage(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'evidence.json'
            first = H.record_reliability(self.evidence(), path, NOW)
            saved = path.read_bytes()
            repeated = self.evidence(NOW + timedelta(minutes=10))
            repeated['sources'][0]['state'] = 'failed'
            result = H.record_reliability(repeated, path, NOW + timedelta(minutes=10))
            self.assertEqual(result['recording'], 'already-observed')
            self.assertEqual(path.read_bytes(), saved, 'a retry cannot rewrite the observed window')
            later = NOW + timedelta(hours=1)
            result = H.record_reliability(self.evidence(later), path, later)
            self.assertEqual((result['observedWindows'], result['unobservedWindows']), (2, 1))
            self.assertEqual(result['eligibleSourceChecks'], 4, 'do not fabricate eligibility for missing windows')
            self.assertEqual(first['startedAt'], result['startedAt'])
            view = H.reliability_view(H.reliability_history(path), later + timedelta(minutes=30))
            self.assertEqual(view['expectedWindowsSinceRetainedStart'], 3, 'current unobserved window is still pending')

    def test_reliability_replay_future_incomplete_and_non_live_observations_are_not_recorded(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'evidence.json'
            cases = [self.evidence(NOW - timedelta(minutes=6)), self.evidence(NOW + timedelta(seconds=1)),
                     dict(self.evidence(), mode='dry-run'), dict(self.evidence(), sources=[])]
            for data in cases:
                with self.subTest(data=data):
                    result = H.record_reliability(data, path, NOW)
                    self.assertEqual(result['state'], 'not-started')
                    self.assertIsNone(result['freshPercent'])
                    self.assertFalse(path.exists())

    def test_reliability_daily_delivery_is_snapshot_and_no_play_or_withheld_is_not_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'evidence.json'
            data = self.evidence()
            data['deliveriesLast48h'].update(withheld=1, xConfirmed=2)
            H.record_reliability(data, path, NOW)
            data['checkedAt'] = H.gates.stamp(NOW + timedelta(minutes=30))
            result = H.record_reliability(data, path, NOW + timedelta(minutes=30))
            row = result['days'][0]
            self.assertEqual(row['latestDeliverySnapshot48h']['xConfirmed'], 2, 'same posts are not counted twice')
            self.assertEqual(row['latestDeliverySnapshot48h']['withheld'], 1)
            self.assertEqual(row['desk'], {'ok': 2, 'late': 0, 'failed': 0, 'unknown': 0})
            self.assertEqual(row['latestSelection'], 'no-new-play')
            data['checkedAt'] = H.gates.stamp(NOW + timedelta(days=1))
            data['desk'] = {'outcome': 'not-ok-or-unknown'}
            result = H.record_reliability(data, path, NOW + timedelta(days=1))
            self.assertEqual(result['daysObserved'], 2)
            self.assertEqual(result['days'][-1]['desk']['unknown'], 1)
            self.assertEqual(result['days'][-1]['latestSelection'], 'unknown')

    def test_seven_day_operational_proof_is_distinct_from_model_readiness(self):
        today = NOW.astimezone(H.gates.EASTERN).date()
        days = []
        for offset in range(7, 0, -1):
            days.append({'date': (today - timedelta(days=offset)).isoformat(),
                         'observedWindows': 48, 'freshPercent': 100,
                         'desk': {'ok': 48, 'late': 0, 'failed': 0, 'unknown': 0},
                         'latestSelection': 'no-new-play',
                         'latestDeliverySnapshot48h': {
                             'xOverdue': 0, 'xFailed': 0,
                             'discordOverdue': 0, 'discordFailed': 0}})
        proof = H.operational_proof(days, NOW)
        self.assertEqual((proof['state'], proof['passedDays']), ('demonstrated', 7))
        self.assertIn('not betting-model validation', proof['meaning'])
        view = H.reliability_view({}, NOW)
        self.assertEqual(view['readiness'], 'not-assessed')

        days[-1]['freshPercent'] = 89
        days[-1]['latestDeliverySnapshot48h']['xOverdue'] = 1
        proof = H.operational_proof(days, NOW)
        self.assertEqual((proof['state'], proof['passedDays']), ('failures-recorded', 6))
        self.assertEqual(proof['days'][-1]['reasons'],
                         ['required-source freshness 89% below 90%', 'X overdue: 1'])

    def test_seven_day_operational_proof_keeps_missing_or_unknown_evidence_failed(self):
        proof = H.operational_proof([], NOW)
        self.assertEqual((proof['state'], proof['passedDays']), ('collecting', 0))
        self.assertTrue(all(row['reasons'] == ['no observed monitor evidence'] for row in proof['days']))

    def test_reliability_missing_delivery_log_is_unknown_not_zero_success(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            data = H.summary(root, root / 'private', root, NOW)
            self.assertEqual(data['deliveryLogState'], 'unknown')
            result = H.record_reliability(data, root / 'evidence.json', NOW)
            self.assertTrue(all(value is None for value in result['days'][0]['latestDeliverySnapshot48h'].values()))
            self.write(root, 'data/x-posted.json', {'posts': []})
            data = H.summary(root, root / 'private', root, NOW)
            self.assertEqual(data['deliveryLogState'], 'available')

    def test_reliability_required_failure_staleness_and_invalid_are_separate(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'evidence.json'
            data = self.evidence()
            for row, state in zip(data['sources'], ('failed', 'stale', 'invalid')):
                row.update(requiredNow=True, state=state)
            data['issues'] = [{'code': 'desk-failed'}]
            result = H.record_reliability(data, path, NOW)
            row = result['days'][0]
            self.assertEqual((row['failed'], row['stale'], row['invalid'], row['unknown']), (1, 1, 1, 0))
            self.assertEqual(row['desk']['failed'], 1)
            self.assertEqual(result['freshPercent'], 0)

    def test_reliability_rolling_retention_preserves_start_without_backfilled_success(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'evidence.json'
            for offset in range(60):
                now = NOW + timedelta(days=offset)
                result = H.record_reliability(self.evidence(now), path, now)
            stored = json.loads(path.read_text())
            self.assertEqual(len(stored['samples']), H.RELIABILITY_DAYS)
            self.assertEqual(result['startedAt'], H.gates.stamp(NOW))
            self.assertEqual(result['retainedFrom'], H.gates.stamp(NOW + timedelta(days=4)))
            self.assertGreater(result['unobservedWindows'], 2500)
            self.assertEqual(result['readiness'], 'not-assessed', 'elapsed days never approve launch')
            self.assertLess(path.stat().st_size, 100000)

    def test_reliability_corrupt_history_is_preserved_and_secrets_are_never_copied(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'evidence.json'
            data = self.evidence()
            data.update(webhook='secret-token', text='private post', issues=[{'code': 'other', 'message': 'secret error'}])
            data['deliveriesLast48h']['error'] = 'secret-response'
            H.record_reliability(data, path, NOW)
            for secret in ('secret-token', 'private post', 'secret error', 'secret-response'):
                self.assertNotIn(secret, path.read_text())
            path.write_text('{incomplete')
            result = H.record_reliability(data, path, NOW)
            self.assertEqual(result['state'], 'unavailable')
            self.assertEqual(path.read_text(), '{incomplete')

    def test_monitor_records_reliability_without_notifications_or_public_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            data = H.summary(root, root / 'private', root, NOW)
            before = {p: p.read_bytes() for p in (root / 'site').rglob('*') if p.is_file()}
            actual = H.record_reliability
            with mock.patch.object(H, 'record_reliability', side_effect=lambda data, path: actual(data, path, NOW)), \
                    mock.patch('urllib.request.urlopen', side_effect=AssertionError('no network')):
                notify = mock.Mock()
                self.assertEqual(H.monitor(data, root / 'private/desk-health.json', notify), 'quiet')
            notify.assert_not_called()
            journal = root / 'private/desk-health-reliability.json'
            self.assertTrue(journal.is_file())
            rendered = (root / 'private/desk-health.html').read_text()
            for text in ('Prospective reliability evidence', '2/2', 'No-new-play', 'readiness is not assessed'):
                self.assertIn(text, rendered)
            summary = H.summary(root, root / 'private', root, NOW)
            self.assertEqual(summary['reliability']['observedWindows'], 1)
            self.assertIn('2/2', H.markdown(summary))
            self.assertEqual(before, {p: p.read_bytes() for p in (root / 'site').rglob('*') if p.is_file()})
            self.assertFalse(list(root.rglob('*.tmp')))

    def post(self, identity, **values):
        if values.get('sentAt'):
            values.setdefault('link', 'https://x.com/keenkooks/status/123')
            values.setdefault('tweetId', '123')
        if (values.get('discord') or {}).get('state') == 'sent':
            values['discord'].setdefault('messageId', '456')
        return {'id': identity, 'dueAt': H.gates.stamp(NOW - timedelta(hours=1)),
                'bufferPostId': 'stored-provider-id', **values}

    def test_delivery_cohorts_deduplicate_per_channel_without_summing_snapshots(self):
        sent = self.post('one', sentAt=H.gates.stamp(NOW - timedelta(minutes=59)),
                         discord={'state': 'sent'})
        failed = self.post('two', error='private response', discord={'state': 'failed', 'error': 'private webhook'})
        book = {'posts': [sent, dict(sent), failed]}
        result = H.delivery_cohorts(book, NOW)
        self.assertEqual(result, H.delivery_cohorts(book, NOW), 'repeat checks are deterministic, not accumulated')
        for cohort in result['cohorts']:
            self.assertEqual((cohort['duePosts'], cohort['duplicateRowsIgnored']), (2, 1))
            for counts in cohort['channels'].values():
                self.assertEqual((counts['eligibleDue'], counts['confirmed'], counts['recordedFailure']), (2, 1, 1))
        for secret in ('one', 'two', 'private response', 'private webhook', 'stored-provider-id'):
            self.assertNotIn(secret, json.dumps(result))

    def test_delivery_cohorts_use_due_time_not_sent_time_and_have_exact_boundaries(self):
        rows = [self.post('week-boundary', dueAt=H.gates.stamp(NOW - timedelta(days=7))),
                self.post('before-week', dueAt=H.gates.stamp(NOW - timedelta(days=7, seconds=1))),
                self.post('month-boundary', dueAt=H.gates.stamp(NOW - timedelta(days=28))),
                self.post('old-but-confirmed-now', dueAt=H.gates.stamp(NOW - timedelta(days=29)), sentAt=H.gates.stamp(NOW)),
                self.post('future', dueAt=H.gates.stamp(NOW + timedelta(seconds=1))),
                self.post('exact-now', dueAt=H.gates.stamp(NOW))]
        result = H.delivery_cohorts({'posts': rows}, NOW)
        week, month = result['cohorts']
        self.assertEqual((week['duePosts'], month['duePosts']), (2, 4))
        self.assertEqual((week['futureDuePostsExcluded'], month['futureDuePostsExcluded']), (1, 1))
        self.assertEqual((week['olderDuePostsExcluded'], month['olderDuePostsExcluded']), (3, 1))
        self.assertEqual(week['channels']['x']['pending'], 1)
        self.assertEqual(week['channels']['x']['overdueUnconfirmed'], 1)

    def test_delivery_cohort_holds_and_cancellations_do_not_erase_already_sent_discord(self):
        cancelled = H.gates.stamp(NOW - timedelta(minutes=30))
        rows = [self.post('withheld', precheck={'result': 'withheld'}, cancelledAt=cancelled),
                self.post('cancelled', cancelledAt=cancelled),
                self.post('discord-public-before-pull', cancelledAt=cancelled, precheck={'result': 'withheld'},
                          discord={'state': 'sent', 'sentAt': H.gates.stamp(NOW - timedelta(hours=1, minutes=15))})]
        cohort = H.delivery_cohorts({'posts': rows}, NOW)['cohorts'][0]
        x, discord = cohort['channels']['x'], cohort['channels']['discord']
        self.assertEqual((x['eligibleDue'], x['withheld'], x['cancelled']), (0, 2, 1))
        self.assertEqual((discord['eligibleDue'], discord['confirmed'], discord['withheld'], discord['cancelled']), (1, 1, 1, 1))

    def test_delivery_cohort_unknown_identity_time_and_mirror_eligibility_stay_unknown(self):
        rows = [self.post('', sentAt=H.gates.stamp(NOW)), self.post('no-time', dueAt=None),
                self.post('bad-time', dueAt='not-a-timestamp'), self.post('no-mirror'),
                self.post('no-intent', bufferPostId=None), 'invalid row']
        result = H.delivery_cohorts({'posts': rows}, NOW)
        self.assertEqual(result['state'], 'partial')
        self.assertEqual((result['unknownIdentityRows'], result['unknownDueIdentities'], result['invalidRows']), (1, 2, 1))
        channels = result['cohorts'][0]['channels']
        self.assertEqual((channels['x']['eligibleDue'], channels['x']['unknownEligibility']), (1, 1))
        self.assertEqual((channels['discord']['eligibleDue'], channels['discord']['unknownEligibility']), (0, 2))
        self.assertFalse(channels['x']['knownRowsClassified'])

    def test_delivery_cohort_conflicting_duplicates_are_order_independent_and_unknown(self):
        rows = [self.post('state-conflict'), self.post('state-conflict', sentAt=H.gates.stamp(NOW)),
                self.post('time-conflict'), self.post('time-conflict', dueAt=H.gates.stamp(NOW - timedelta(days=10)))]
        result = H.delivery_cohorts({'posts': rows}, NOW)
        self.assertEqual(result, H.delivery_cohorts({'posts': list(reversed(rows))}, NOW))
        self.assertEqual(result['unknownDueIdentities'], 1)
        x = result['cohorts'][0]['channels']['x']
        self.assertEqual((x['eligibleDue'], x['unknownEligibility'], x['duplicateConflicts']), (0, 1, 1))

    def test_delivery_cohort_future_or_invalid_confirmation_is_not_success(self):
        rows = [self.post('future-time', sentAt=H.gates.stamp(NOW + timedelta(seconds=1)),
                          discord={'state': 'sent', 'sentAt': H.gates.stamp(NOW + timedelta(seconds=1))}),
                self.post('invalid-time', sentAt='bad', discord={'state': 'sent', 'sentAt': 'bad'})]
        channels = H.delivery_cohorts({'posts': rows}, NOW)['cohorts'][0]['channels']
        for counts in channels.values():
            self.assertEqual((counts['eligibleDue'], counts['unknown'], counts['confirmed']), (2, 2, 0))

    def test_delivery_cohort_discord_waits_for_x_without_inventing_a_ready_time(self):
        rows = [self.post('waiting-for-x', discord={'state': 'pending'}),
                self.post('future-ready', discord={'state': 'pending', 'readyAt': H.gates.stamp(NOW + timedelta(minutes=5))}),
                self.post('past-ready', discord={'state': 'pending', 'readyAt': H.gates.stamp(NOW - timedelta(minutes=20))})]
        counts = H.delivery_cohorts({'posts': rows}, NOW)['cohorts'][0]['channels']['discord']
        self.assertEqual((counts['eligibleDue'], counts['pending'], counts['overdueUnconfirmed'], counts['recordedFailure']), (3, 2, 1, 0))

    def test_missing_corrupt_log_has_unknown_cohorts_not_empty_success(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            data = H.summary(root, root / 'private', root, NOW)
            self.assertEqual(data['deliveryCohorts']['state'], 'unknown')
            path = root / 'data/x-posted.json'
            path.write_text('{broken')
            data = H.summary(root, root / 'private', root, NOW)
            self.assertEqual(data['deliveryCohorts']['state'], 'unknown')
            self.assertEqual(data['deliveryCohorts']['cohorts'], [])
            self.write(root, 'data/x-posted.json', {'posts': []})
            data = H.summary(root, root / 'private', root, NOW)
            self.assertEqual(data['deliveryCohorts']['state'], 'available')
            self.assertEqual(data['deliveryCohorts']['cohorts'][0]['channels']['x']['eligibleDue'], 0)
            self.assertEqual(data['desk']['selection'], 'no-new-play')

    def test_delivery_cohort_html_and_weekly_text_are_private_allowlisted_and_caveated(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.fixture(root)
            self.write(root, 'data/x-posted.json', {'posts': [self.post('private-id', error='secret-error', text='private-text')]})
            before = (root / 'data/x-posted.json').read_bytes()
            with mock.patch('urllib.request.urlopen', side_effect=AssertionError('no network')), \
                    mock.patch('subprocess.run', side_effect=AssertionError('no process/model')):
                data = H.summary(root, root / 'private', root, NOW)
                page, weekly = H.html_report(data), H.markdown(data)
            for secret in ('private-id', 'secret-error', 'private-text', 'stored-provider-id'):
                self.assertNotIn(secret, json.dumps(data) + page + weekly)
            self.assertIn('Distinct scheduled-post outcomes', page)
            self.assertIn('0/1', page)
            self.assertIn('never add them', page)
            self.assertIn('not on-time performance', weekly)
            self.assertIn('No-new-play is not a delivery event', weekly)
            self.assertEqual(before, (root / 'data/x-posted.json').read_bytes())


if __name__ == '__main__':
    unittest.main()
