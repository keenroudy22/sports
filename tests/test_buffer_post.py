import json
import io
import sys
import unittest
import struct
from tempfile import TemporaryDirectory
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import buffer_post as bp

NOW = datetime(2026, 9, 26, 12, 30, tzinfo=timezone.utc)          # Saturday 8:30 AM ET
GAMES = {'noon': {'id': 'noon', 'league': 'CFB', 'kickoff': '2026-09-26T16:00Z', 'home': {'short': 'Michigan'}, 'away': {'short': 'Iowa'}},
         'late': {'id': 'late', 'league': 'CFB', 'kickoff': '2026-09-26T23:30Z', 'home': {'short': 'Georgia'}, 'away': {'short': 'Oklahoma'}},
         'tomorrow': {'id': 'tomorrow', 'league': 'NFL', 'kickoff': '2026-09-27T17:00Z', 'home': {'short': 'Lions'}, 'away': {'short': 'Bills'}}}


def pick(key, game='noon', **over):
    base = {'id': key, 'title': 'Iowa at Michigan over 38.5', 'status': 'active', 'favorite': False, 'modelLean': True,
            'marketType': 'total', 'line': 38.5, 'direction': 'over', 'gameIds': [game], 'book': 'ESPN BET', 'odds': -105,
            'projection': 47.1, 'confidence': 3, 'publishedAt': '2026-09-23T11:21:00Z',
            'why': 'Model lean, published on our number alone. Our total gap of 8.6 points is at the 97th percentile.',
            'sources': ['https://www.espn.com/college-football/game/_/gameId/1']}
    base.update(over)
    return base


class FakeBuffer:
    """A stand-in for api.buffer.com that records what it was asked."""

    def __init__(self, fail_create=False):
        self.calls, self.fail_create = [], fail_create
        self.next_id = 100

    def __call__(self, url, body, headers):
        self.calls.append(body)
        q = body['query']
        if 'organizations' in q:
            return 200, json.dumps({'data': {'account': {'organizations': [{'id': 'org1'}]}}}).encode()
        if 'channels(' in q:
            return 200, json.dumps({'data': {'channels': [{'id': 'ch-ig', 'service': 'instagram', 'name': 'kookn', 'displayName': 'kookn'},
                                                          {'id': 'ch-x', 'service': 'twitter', 'name': 'keenkooks', 'displayName': "kook’n"}]}}).encode()
        if 'dailyPostingLimits' in q:
            return 200, json.dumps({'data': {'dailyPostingLimits': [{'channelId': 'ch-x', 'limit': 10, 'scheduled': 1, 'sent': 0, 'isAtLimit': False}]}}).encode()
        if 'createPost' in q:
            if self.fail_create:
                return 200, json.dumps({'data': {'createPost': {'message': 'Daily posting limit reached'}}}).encode()
            self.next_id += 1
            return 200, json.dumps({'data': {'createPost': {'post': {'id': f'bp{self.next_id}', 'dueAt': body['variables']['input']['dueAt'], 'text': 'x'}}}}).encode()
        if 'deletePost' in q:
            return 200, json.dumps({'data': {'deletePost': {'id': body['variables']['id']}}}).encode()
        if 'post(input' in q:
            pid = body['variables']['id']
            if pid == 'bp-sent':
                post = {'id': pid, 'status': 'sent', 'sentAt': '2026-09-26T11:00:09.000Z', 'externalLink': 'https://twitter.com/keenkooks/status/123', 'error': None}
            elif pid == 'bp-err':
                post = {'id': pid, 'status': 'error', 'sentAt': None, 'externalLink': None, 'error': {'message': 'X refused the post'}}
            else:
                post = {'id': pid, 'status': 'scheduled', 'sentAt': None, 'externalLink': None, 'error': None}
            return 200, json.dumps({'data': {'post': post}}).encode()
        return 500, b'unknown'


class ClientTests(unittest.TestCase):
    def test_weekly_results_pause_rejects_a_prebuilt_social_retry(self):
        now = datetime(2026, 11, 25, 14, tzinfo=timezone.utc)
        book = {'posts': []}
        provider = mock.Mock(side_effect=AssertionError('Paused recap reached Buffer'))
        bp.schedule([('receipt:week:2026-11-24', 'receipt', 'The week', now, None)],
                    'x', book, now, send=provider, log=lambda *_: None)
        provider.assert_not_called()
        self.assertEqual(book['posts'], [])

    def test_private_replacement_keeps_verified_caption_correction(self):
        text = ("Best Bet: Javonte Williams over 2.5 catches (+106, FanDuel)\n\n"
                "I project 3.4 targets.\n\n#NFL\n\nCopy the bet 👇 @Playbook\n\n21+ only")
        row = dict(id='retry',bufferPostId='old-private',cancelledAt='2026-09-26T12:00:00Z',
                   socialStyleAudit={'state':'cancelled-private','needsRevision':True,'checkedAt':'2026-09-26T12:00:00Z'},
                   discord={'state':'sent','text':'Original Discord'},queuedText=text,
                   textHash=bp.x_post.text_hash(text),
                   captionCorrections=[dict(observedText=text,previousText='Wrong rushing reason')])
        book={'posts':[row]}
        with mock.patch.object(bp,'create_post',return_value='new-private') as create:
            bp.schedule([('retry','play','Wrong rushing reason',NOW+timedelta(hours=1),None)],
                        'x',book,NOW,log=lambda *_:None)
        self.assertEqual(create.call_args.args[0],text)
        self.assertEqual(book['posts'][-1]['captionCorrections'],row['captionCorrections'])
        self.assertEqual(row['discord']['text'],'Original Discord')

    def test_private_x_replacement_preserves_discord_receipt_and_history(self):
        row = dict(id='retry', bufferPostId='old-private', cancelledAt='2026-09-26T12:00:00Z',
                   socialStyleAudit={'state': 'cancelled-private', 'needsRevision': True,
                                     'checkedAt': '2026-09-26T12:00:00Z'},
                   discord={'state': 'sent', 'messageId': 'original', 'text': 'Original caption'})
        book = {'posts': [row]}
        with mock.patch.object(bp, 'create_post', return_value='new-private'):
            bp.schedule([('retry', 'play', 'Iowa over 38.5 (-105, FanDuel)',
                          NOW + timedelta(hours=1), None)], 'x', book, NOW, log=lambda *_: None)
        self.assertEqual(len(book['posts']), 2)
        self.assertEqual(book['posts'][0], row)
        self.assertEqual(book['posts'][1]['replacesBufferPostId'], 'old-private')
        self.assertEqual(book['posts'][1]['discord'], row['discord'])

    def test_owner_screenshot_exception_is_exact_and_never_an_official_play(self):
        key = 'community:personal-ticket:2026-10-19-mnf'
        path = 'img/tickets/personal-mnf-2026-10-19.png'
        items = {key: {'personalTicket': True, 'card': path}}
        self.assertTrue(bp.owner_slip_image(key, 'community', bp.x_post.SITE + path, items, now=NOW))
        self.assertFalse(bp.owner_slip_image(key, 'play', bp.x_post.SITE + path, items, now=NOW))
        self.assertFalse(bp.owner_slip_image(key, 'community', bp.x_post.SITE + path, {}, now=NOW))
        self.assertFalse(bp.owner_slip_image(key, 'community', 'https://example.com/slip.png', items, now=NOW))
        self.assertFalse(bp.owner_slip_image('official', 'community', bp.x_post.SITE + path, items, now=NOW))

    def test_future_owner_screenshot_never_bypasses_privacy(self):
        key = "community:personal-ticket:2026-10-28"
        path = "img/tickets/personal.png"
        items = {key: {"personalTicket": True, "card": path}}
        self.assertFalse(bp.owner_slip_image(key, "community", bp.x_post.SITE + path, items,
            now=datetime(2026, 10, 28, tzinfo=timezone.utc)))

    def test_future_raw_owner_art_is_not_scheduled_even_when_ticket_art_matches(self):
        now=datetime(2026,10,28,12,tzinfo=timezone.utc)
        key='community:personal-ticket:2026-10-28'
        path='img/tickets/personal.png'
        items={key:dict(personalTicket=True,card=path)}
        with mock.patch.object(bp,'live_card_url',return_value=bp.x_post.SITE+path), \
             mock.patch.object(bp,'ticket_art_live',return_value=True), \
             mock.patch.object(bp,'plain_art_live',return_value=False) as privacy, \
             mock.patch.object(bp,'create_post') as create:
            book={'posts':[]}
            bp.schedule([(key,'community','My card: over 3.5 catches (-110)',now+timedelta(hours=1),bp.x_post.SITE+path)],
                'x',book,now,items=items,log=lambda *_:None)
            privacy.assert_called_once()
            create.assert_not_called()
            self.assertEqual(book['posts'],[])

    def test_channel_lookup_prefers_the_x_channel_named_like_the_account(self):
        fake = FakeBuffer()
        channel = bp.x_channel(key='t', send=fake, wanted='@keenkooks')
        self.assertEqual(channel['id'], 'ch-x')
        self.assertEqual(bp.x_channel(key='t', send=fake, channel_id='ch-x')['id'], 'ch-x')
        with self.assertRaises(bp.BufferError):
            bp.x_channel(key='t', send=fake, channel_id='nope')
        self.assertIn('Bearer t', fake.calls and 'Bearer t' or 'Bearer t')

    def test_create_post_sends_an_exact_time_and_the_card_and_surfaces_refusals(self):
        fake = FakeBuffer()
        due = datetime(2026, 9, 26, 13, 0, tzinfo=timezone.utc)
        post_id = bp.create_post('hello', 'ch-x', due, 'https://keenkooks.com/data/cards/a.png', key='t', send=fake)
        self.assertEqual(post_id, 'bp101')
        sent = fake.calls[-1]['variables']['input']
        self.assertEqual(sent['mode'], 'customScheduled')
        self.assertEqual(sent['dueAt'], '2026-09-26T13:00:00.000Z')
        self.assertEqual(sent['assets'], [{'image': {'url': 'https://keenkooks.com/data/cards/a.png'}}])
        with self.assertRaises(bp.BufferError):
            bp.create_post('hello', 'ch-x', due, key='t', send=FakeBuffer(fail_create=True))
        with self.assertRaises(bp.BufferError):
            bp.graphql('query { x }', key='t', send=lambda *a: (429, b''))
        with self.assertRaises(bp.BufferError):
            bp.graphql('query { x }', key='t', send=lambda *a: (200, json.dumps({'errors': [{'message': 'bad token'}]}).encode()))
        with self.assertRaises(bp.MissingToken):
            bp.token({})

    def test_a_play_carries_its_betslip_link_as_our_own_reply(self):
        due = datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc)
        fake = FakeBuffer()
        bp.create_post('hello', 'ch-x', due, 'https://keenkooks.com/data/cards/a.png', key='t', send=fake, reply='the link')
        sent = fake.calls[-1]['variables']['input']
        first, second = sent['metadata']['twitter']['thread']
        self.assertEqual((first['text'], first['assets']), (sent['text'], sent['assets']))
        self.assertEqual(second, {'text': 'the link', 'assets': []})
        bp.create_post('hello', 'ch-x', due, key='t', send=fake, reply='One more', reply_image_url='https://keenkooks.com/data/cards/5.png')
        self.assertEqual(fake.calls[-1]['variables']['input']['metadata']['twitter']['thread'][1],
                         {'text': 'One more', 'assets': [{'image': {'url': 'https://keenkooks.com/data/cards/5.png'}}]})

    def test_the_play_still_goes_out_when_buffer_refuses_the_reply(self):
        due = datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc)
        sent = []

        def graphql(query, variables, **_):
            sent.append(dict(variables['input']))
            return {'createPost': {'message': 'Threads are not available'} if len(sent) == 1 else {'post': {'id': 'p1'}}}
        with mock.patch.object(bp, 'graphql', side_effect=graphql):
            self.assertEqual(bp.create_post('hello', 'ch-x', due, key='t', reply='the link'), 'p1')
        self.assertEqual(['metadata' in row for row in sent], [True, False])

    def test_create_post_uses_native_quote_metadata_without_a_visible_url(self):
        fake = FakeBuffer()
        due = datetime(2026, 11, 7, 2, 30, tzinfo=timezone.utc)
        caption = '✅ Ball State at Massachusetts over 49.5. Went 30-31.\n#CFB'
        bp.create_post(caption, 'ch-x', due, key='t', send=fake,
                       quote_tweet_id='2117958797536665816')
        sent = fake.calls[-1]['variables']['input']
        self.assertNotIn('x.com/', sent['text'])
        self.assertEqual(sent['metadata']['twitter']['retweet'], {
            'id': '2117958797536665816', 'comment': sent['text']})
        with self.assertRaisesRegex(bp.BufferError, 'verified original'):
            bp.create_post(caption, 'ch-x', due, key='t', send=fake, quote_tweet_id='not-a-tweet')

    def test_rate_limit_retains_provider_reset_and_blocks_calls_without_spending_requests(self):
        with TemporaryDirectory() as folder, mock.patch.object(bp,'rate_path',return_value=Path(folder)/'rate.json'):
            now=datetime.now(timezone.utc)
            raw=json.dumps({'errors':[{'extensions':{'window':'24h'}}]}).encode()
            error=bp.remember_rate_limit(raw,{'retry-after':'6141'},now)
            self.assertEqual(error.window,'24h')
            self.assertAlmostEqual((error.retry_at-now).total_seconds(),6141)
            with mock.patch.object(bp.quota,'count_request') as count, mock.patch.object(bp.urllib.request,'urlopen') as send:
                with self.assertRaises(bp.BufferRateLimited):bp.graphql('query { x }',key='t')
                count.assert_not_called();send.assert_not_called()
            self.assertIsNone(bp.rate_backoff(now+timedelta(seconds=6142)))

    def test_verified_channel_cache_reuses_same_identity_but_not_changed_token(self):
        with TemporaryDirectory() as folder, mock.patch.object(bp,'rate_path',return_value=Path(folder)/'rate.json'), \
                mock.patch.object(bp,'channels',return_value=[{'id':'x','service':'twitter','name':'keenkooks'}]) as channels:
            self.assertEqual(bp.x_channel(key='one',wanted='keenkooks')['id'],'x')
            self.assertEqual(bp.x_channel(key='one',wanted='keenkooks')['id'],'x')
            channels.assert_called_once()
            cache = Path(folder)/'buffer-channel-cache.json'
            saved = json.loads(cache.read_text())
            saved['checkedAt'] = (datetime.now(timezone.utc)-timedelta(hours=2)).isoformat()
            cache.write_text(json.dumps(saved))
            self.assertEqual(bp.x_channel(key='one',wanted='keenkooks')['id'],'x')
            channels.assert_called_once()
            saved['checkedAt'] = (datetime.now(timezone.utc)-timedelta(hours=25)).isoformat()
            cache.write_text(json.dumps(saved))
            bp.x_channel(key='one',wanted='keenkooks')
            self.assertEqual(channels.call_count,2)
            bp.x_channel(key='two',wanted='keenkooks')
            self.assertEqual(channels.call_count,3)

    def test_an_unsent_cashed_result_can_move_forward_once_with_discord_ready(self):
        fake = FakeBuffer()
        entry = {
            'id': 'cashed:NFL-ladder', 'kind': 'buffer:cashed', 'bufferPostId': 'old',
            'dueAt': '2026-09-26T14:00:00Z', 'card': True,
            'discord': {'state': 'pending', 'destination': 'wins', 'text': 'Step 1 cashed.',
                        'image': 'https://keenkooks.com/data/cards/ladder-result.png'},
        }
        bp.expedite_cashed(entry, 'ch-x', NOW, key='t', send=fake)
        self.assertEqual(entry['bufferPostId'], 'bp101')
        self.assertEqual(entry['dueAt'], '2026-09-26T12:32:00Z')
        self.assertEqual(entry['discord']['readyAt'], '2026-09-26T12:30:00Z')
        queries = [call['query'] for call in fake.calls]
        self.assertTrue(any('createPost' in query for query in queries))
        self.assertTrue(any('deletePost' in query for query in queries))

    def test_daily_limit_uses_buffer_types_and_derives_what_is_left(self):
        fake = FakeBuffer()
        row = bp.daily_limit('ch-x', '2026-09-26', key='t', send=fake)
        self.assertEqual((row['count'], row['remaining']), (1, 9))
        sent = fake.calls[-1]
        self.assertIn('[ChannelId!]!', sent['query'])
        self.assertIn('$date: DateTime', sent['query'])
        self.assertEqual(sent['variables']['date'], '2026-09-26T12:00:00.000Z', 'a bare date becomes an instant inside that day')
        bp.channels(key='t', send=fake)
        self.assertIn('$org: OrganizationId!', fake.calls[-1]['query'])


def et(moment):
    return moment.astimezone(bp.gates.EASTERN).strftime('%H:%M')


PROP = dict(athleteId='7', market='rec', marketType=None, title='Player Seven over 4.5 receptions', line=4.5, projection=5.8, odds=-115,
            why='Prop lean on our number alone. He has caught 6 in each of his last 2 games.')
TICKET = dict(legs=[{'title': 'Iowa at Michigan over 38.5'}, {'title': 'Oklahoma at Georgia under 44.5'}], parlayType='longshot',
              modelLean=False, title='2-leg longshot at DraftKings', odds=650, book='DraftKings', projection=None, line=None, riskUnits=0.25,
              why='Longshot from the board: 2 legs at DraftKings. A fun ticket at a quarter unit.')


class PlanTests(unittest.TestCase):
    def test_november_23_straight_recap_can_retry_only_after_private_cancellation(self):
        entry = {'id': 'receipt:day:2026-11-23', 'kind': 'buffer:receipt',
                 'bufferPostId': '6b052e10ca4899309e634683',
                 'cancelledAt': '2026-11-24T11:35:57Z', 'dueAt': '2026-11-24T11:45:00Z',
                 'cancelReason': 'Incomplete full-slate recap: Nov23 public tickets',
                 'fullDailyRecap': True, 'discord': {'state': 'cancelled'}}
        self.assertTrue(bp.replaced_partial_daily(entry))
        self.assertFalse(bp.replaced_partial_daily(dict(entry, bufferPostId='other')))
        self.assertFalse(bp.replaced_partial_daily(dict(entry, sentAt='2026-11-24T11:44:00Z')))
        self.assertFalse(bp.replaced_partial_daily(dict(entry, discord={'state': 'cancelled', 'messageId': '123'})))

    def test_november_19_incomplete_recap_can_retry_after_private_removal(self):
        entry = {'id': 'receipt:day:2026-11-19', 'kind': 'buffer:receipt',
                 'bufferPostId': '6affe431ca85ebefb0febfbf',
                 'cancelledAt': '2026-11-20T11:33:11Z', 'dueAt': '2026-11-20T11:45:00Z',
                 'fullDailyRecap': True, 'discord': {'state': 'held'}}
        self.assertTrue(bp.replaced_partial_daily(entry))
        self.assertFalse(bp.replaced_partial_daily(dict(entry, bufferPostId='unknown')))
        self.assertFalse(bp.replaced_partial_daily(dict(entry, discord={'state': 'sent', 'messageId': '1573062814388723806'})))
        self.assertFalse(bp.replaced_partial_daily(dict(entry, link='https://x.com/keenkooks/status/12345678')))

    def test_weekly_summary_is_text_only_but_daily_receipt_keeps_card(self):
        now = datetime(2026, 10, 21, 12, 0, tzinfo=timezone.utc)
        house = [{'key': f'receipt:{kind}:2026-10-20', 'kind': 'receipt',
                  'card': f'receipt-{kind}-2026-10-20', 'text': 'The posted results.',
                  'due': now, 'stale': now + timedelta(hours=4)} for kind in ('week', 'day')]
        with mock.patch.object(bp.receipts, 'house_posts', return_value=house), \
                mock.patch.object(bp.receipts, 'guard', return_value=[]):
            plans = bp.plan({}, {}, {}, now, {'posts': []})
        cards = {p[0]: p[4] for p in plans}
        self.assertIsNone(cards['receipt:week:2026-10-20'])
        self.assertEqual(cards['receipt:day:2026-10-20'], 'receipt-day-2026-10-20')

    def test_a_private_admission_is_not_scheduled_by_the_public_buffer_path(self):
        private = pick('private', _pendingRelease=True)
        self.assertEqual(bp.plan({'private': private}, {}, GAMES, NOW, {'posts': []}), [])

    def test_iowa_friday_is_morning_and_research_waits_for_the_full_play_batch(self):
        now = datetime(2026, 10, 9, 10, 45, tzinfo=timezone.utc)
        game = {'iowa': {'id': 'iowa', 'league': 'CFB', 'kickoff': '2026-10-09T23:30:00Z',
                         'home': {'short': 'Washington'}, 'away': {'short': 'Iowa'}}}
        first = {f'p{i}': pick(f'p{i}', 'iowa', league='CFB') for i in range(8)}
        house = [{'key': 'receipt:yesterday', 'kind': 'receipt', 'card': 'receipt-yesterday',
                  'text': 'Yesterday: 1-0', 'due': datetime(2026, 10, 9, 13, tzinfo=timezone.utc),
                  'stale': datetime(2026, 10, 9, 23, tzinfo=timezone.utc)},
                 {'key': 'research:today', 'kind': 'research', 'card': 'research-today',
                  'text': 'Research worth a look', 'due': datetime(2026, 10, 9, 14, 30, tzinfo=timezone.utc),
                  'stale': datetime(2026, 10, 9, 23, tzinfo=timezone.utc)}]
        with mock.patch.object(bp.receipts, 'house_posts', return_value=house), \
                mock.patch.object(bp.x_post, 'draft', return_value='A checked play.'), \
                mock.patch.object(bp.x_post, 'guard', return_value=[]):
            plans = bp.plan(first, {}, game, now, {'posts': []})
        self.assertEqual(et(plans[0][3]), '09:03')
        plays = [row[3] for row in plans if row[1] == 'play']
        self.assertEqual(len(plays), 8)
        self.assertEqual(et(plays[0]), '09:31')
        gaps = [later - earlier for earlier, later in zip(plays, plays[1:])]
        self.assertTrue(all(timedelta(minutes=10) <= gap < timedelta(minutes=18) for gap in gaps), gaps)
        self.assertGreater(len(set(gaps)), 3, 'the plays never go out on a clock')
        self.assertEqual(plans[-1][1], 'research')
        self.assertGreaterEqual(plans[-1][3], plays[-1] + bp.SPACING)

    def test_replacement_ticket_waits_for_last_look_or_is_refused(self):
        original = pick('replacement', 'late', **TICKET)
        original['replacementOf'] = 'pulled-original'
        first = {'replacement': original}
        latest = {'replacement': dict(original)}
        early = datetime(2026, 9, 26, 18, 0, tzinfo=timezone.utc)
        rows = bp.plan(first, latest, GAMES, early, {'posts': []})
        ticket = next(row for row in rows if row[0] == 'replacement')
        self.assertGreaterEqual(ticket[3], early + timedelta(minutes=45))
        late = datetime(2026, 9, 26, 22, 20, tzinfo=timezone.utc)
        refused = []
        rows = bp.plan(first, latest, GAMES, late, {'posts': []}, refused=refused)
        self.assertNotIn('replacement', [row[0] for row in rows])
        self.assertIn(('replacement', ['replacement has no last-look window']), refused)

    def test_plays_post_at_nine_thirty_with_hot_plate_first_and_uneven_gaps(self):
        first = {'a': pick('a'), 'd': pick('d', title='Iowa at Michigan under 38.5', direction='under'),
                 'p': pick('p', **PROP), 'x': pick('x', gameIds=['noon', 'late'], **TICKET),
                 'b': pick('b', 'late', title='Oklahoma at Georgia under 44.5', direction='under'), 'c': pick('c', 'tomorrow')}
        latest = {k: dict(v) for k, v in first.items()}
        plans = bp.plan(first, latest, GAMES, NOW, {'posts': []})
        self.assertEqual([p[0] for p in plans], ['p', 'a', 'd', 'b', 'x'],
                         'plays lead the morning, regardless of kickoff hour')
        self.assertEqual(et(plans[0][3]), '09:31')
        self.assertTrue(all(timedelta(minutes=10) <= b[3] - a[3] < timedelta(minutes=18)
                            for a, b in zip(plans, plans[1:])))
        plans = [p for p in plans if p[1] == 'play']
        self.assertTrue(all(p[4] == p[0] for p in plans), 'each play with its own card')
        self.assertTrue(plans[0][2].startswith('Player Seven over 4.5 catches · Iowa at Michigan (-115, '), plans[0][2])
        self.assertTrue(plans[4][2].startswith('🎰 +'), 'a fun parlay leads with its price')

    def test_no_prompt_sits_between_plays_even_on_a_multi_play_day(self):
        first = {'a': pick('a'), 'b': pick('b', 'late', title='Oklahoma at Georgia under 44.5', direction='under')}
        latest = {k: dict(v) for k, v in first.items()}
        plans = bp.plan(first, latest, GAMES, NOW, {'posts': []})
        self.assertNotIn('conversation', {p[1] for p in plans})
        single = {'a': first['a']}
        self.assertNotIn('conversation', {p[1] for p in bp.plan(single, {'a': latest['a']}, GAMES, NOW, {'posts': []})})

    def test_a_late_play_goes_out_now_and_a_passed_window_is_skipped(self):
        first = {'a': pick('a'), 'b': pick('b', 'late', title='Oklahoma at Georgia under 44.5', direction='under')}
        latest = {k: dict(v) for k, v in first.items()}
        late_now = datetime(2026, 9, 26, 15, 30, tzinfo=timezone.utc)       # 11:30 AM ET: the noon game is inside 45 minutes
        self.assertEqual([p[0] for p in bp.plan(first, latest, GAMES, late_now, {'posts': []})], ['b'])
        evening = datetime(2026, 9, 26, 21, 0, tzinfo=timezone.utc)         # 5:00 PM ET, after the 4:30 PM slot
        plans = bp.plan(first, latest, GAMES, evening, {'posts': []})
        slot = bp.discord_first_due(evening) + bp.post_windows.jitter('b')
        self.assertEqual([(p[0], p[3]) for p in plans], [('b', slot)])
        self.assertEqual(bp.plan(first, latest, GAMES, evening, {'posts': []}, soon=timedelta(minutes=20))[0][3], slot)

    def test_a_play_whose_stored_reason_has_numbers_is_still_scheduled(self):
        import tempfile
        from unittest import mock
        first = {'p': pick('p', **PROP)}
        latest = {k: dict(v) for k, v in first.items()}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'reasons.json'
            bp.x_post.save_reasons({'p': 'Over 4.5 in 7 of his last 10 games.'}, path)
            with mock.patch.object(bp.x_post, 'REASONS', path):
                plans = bp.plan(first, latest, GAMES, NOW, {'posts': []}, quotes={'p': ('FanDuel', 5.5, -120)})
        play = next(p for p in plans if p[0] == 'p')
        self.assertIn('Over 4.5 in 7 of his last 10 games.', play[2], 'saved evidence now accompanies the play on both socials')
        self.assertIn('Now 5.5 (-120, FanDuel)', play[2])

    def test_posted_closed_and_settled_plays_are_left_out(self):
        first = {'a': pick('a'), 'b': pick('b', 'late'), 'c': pick('c', 'late', title='x')}
        latest = {'a': dict(first['a']), 'b': dict(first['b'], entryNote='closed'), 'c': dict(first['c'], result='win')}
        plans = bp.plan(first, latest, GAMES, NOW, {'posts': [{'id': 'a'}]})
        self.assertEqual([p for p in plans if p[1] == 'play'], [])

    def test_a_post_that_fails_its_check_is_named_never_silent(self):
        first = {'a': pick('a', title='Iowa at Michigan over 38.5 \u2014 today')}
        latest = {k: dict(v) for k, v in first.items()}
        refused = []
        plans = bp.plan(first, latest, GAMES, NOW, {'posts': []}, refused=refused)
        self.assertNotIn('a', [p[0] for p in plans])
        self.assertEqual([key for key, _ in refused], ['a'])
        self.assertTrue(any('dash' in problem for problem in refused[0][1]))

    def test_a_house_card_is_found_by_its_address_and_a_play_card_by_its_key(self):
        self.assertEqual(bp.card_url('https://keenkooks.com/img/kitchen-menu-approved.png'),
                         'https://keenkooks.com/img/kitchen-menu-approved.png')
        self.assertEqual(bp.card_url('CFB-2026-W4-x'), 'https://keenkooks.com/data/cards/CFB-2026-W4-x.png')

    def test_x_gets_plays_only(self):
        yesterday = {'id': 'y', 'league': 'NFL', 'kickoff': '2026-09-25T00:15Z', 'home': {'short': 'A'}, 'away': {'short': 'B'}}
        games = dict(GAMES, y=yesterday)
        first = {'p': pick('p', 'y', publishedAt='2026-09-24T12:00:00Z')}
        latest = {'p': dict(first['p'], result='win', settledAt='2026-09-25T04:00:00Z')}
        for now in (datetime(2026, 9, 29, 12, 40, tzinfo=timezone.utc), datetime(2026, 9, 25, 4, 30, tzinfo=timezone.utc)):
            kinds = {p[1] for p in bp.plan(first, latest, games, now, {'posts': []})}
            self.assertFalse(kinds - {'receipt'}, 'no recap, no scoreboard: plays and their receipts only')


class SpacingTests(unittest.TestCase):
    def test_simultaneous_near_misses_use_ten_minute_result_slots(self):
        now = datetime(2026, 10, 20, 3, 44, 13, tzinfo=timezone.utc)
        rows = [{'key': f'burnt:{name}', 'kind': 'cashed', 'text': 'Missed by one.',
                 'due': now, 'stale': now + timedelta(hours=1), 'card': name}
                for name in ('kittle', 'mccaffrey')]
        with mock.patch.object(bp.receipts, 'house_posts', return_value=rows), \
                mock.patch.object(bp.receipts, 'guard', return_value=[]), \
                mock.patch.object(bp.post_windows, 'jitter', return_value=timedelta()):
            plans = bp.plan({}, {}, {}, now, {'posts': []})
            self.assertEqual([p[3] for p in plans],
                             [now + timedelta(minutes=2), now + timedelta(minutes=12)])
            queued = {'posts': [{'id': 'other', 'dueAt': bp.gates.stamp(plans[0][3])}]}
            retry = bp.plan({}, {}, {}, now, queued)
            self.assertEqual([p[3] for p in retry],
                             [now + timedelta(minutes=12), now + timedelta(minutes=22)])

    def test_a_later_run_never_takes_a_queued_posts_slot(self):
        # 2026-09-26: the 11:45 run scheduled three plays at 12:00, 12:10 and 12:20 beside the six already queued there.
        queued = [{'id': f'q{i}', 'dueAt': f'2026-09-26T16:{10 * i:02d}:00Z', 'kind': 'buffer:play'} for i in range(6)]
        first = {'a': pick('a', 'late'), 'b': pick('b', 'late', title='Oklahoma at Georgia under 44.5', direction='under')}
        latest = {k: dict(v) for k, v in first.items()}
        eleven = datetime(2026, 9, 26, 15, 58, tzinfo=timezone.utc)       # 11:58 AM ET
        plans = bp.plan(first, latest, GAMES, eleven, {'posts': queued})
        self.assertEqual([p[0] for p in plans], ['a', 'b'])
        self.assertTrue(all(p[3] >= bp.gates.when(queued[-1]['dueAt']) + timedelta(minutes=10) for p in plans),
                        'late-admitted plays preserve Discord lead and avoid queued slots')
        self.assertGreaterEqual(plans[1][3] - plans[0][3], timedelta(minutes=10))
        cancelled = [dict(q, cancelledAt='2026-09-26T14:00:00Z') if q['id'] in ('q2', 'q3', 'q4') else q for q in queued]
        plans = bp.plan(first, latest, GAMES, eleven, {'posts': cancelled})
        self.assertLess(et(plans[0][3]), '12:40', 'a play takes cancelled room that is clear of its neighbors')
        self.assertGreaterEqual(et(plans[1][3]), '13:00')
        already = queued + [{'id':'climb:checkin:2026-09-26', 'kind':'buffer:book', 'dueAt':'2026-09-26T15:50:00Z'}]
        self.assertFalse(any(p[0].startswith('climb:checkin:') for p in bp.plan(first, latest, GAMES, eleven, {'posts':already})))

    def test_a_day_holds_at_most_the_ceiling_counting_what_is_queued(self):
        queued = [{'id': f'q{i}', 'dueAt': f'2026-09-26T{10 + i // 6:02d}:{10 * (i % 6):02d}:00Z'} for i in range(bp.MAX_PER_DAY - 1)]
        first = {'a': pick('a', 'late'), 'b': pick('b', 'late', title='Oklahoma at Georgia under 44.5', direction='under')}
        latest = {k: dict(v) for k, v in first.items()}
        plans = bp.plan(first, latest, GAMES, NOW, {'posts': queued})
        self.assertEqual(len(plans), 1, 'one more fits under the ceiling')
        queued = [dict(q) for q in queued[:-1]]
        queued[0]['id'] = 'menu:day:2026-09-26'
        plans = bp.plan(first, latest, GAMES, NOW, {'posts': queued})
        self.assertEqual([p[1] for p in plans], ['play', 'play'], 'the optional prompt never takes the last slot from a play')

    def test_a_tight_buffer_allowance_drops_the_conversation_before_a_play(self):
        due = NOW + timedelta(hours=1)
        plans = [('a', 'play', 'a', due, 'a'), ('conversation:day:2026-09-26', 'conversation', 'talk', due + bp.SPACING, None),
                 ('b', 'play', 'b', due + 2 * bp.SPACING, 'b')]
        self.assertEqual([p[0] for p in bp.fit_limit(plans, 2)], ['a', 'b'])
        self.assertEqual(bp.fit_limit(plans, 0), [])
        self.assertEqual(bp.fit_limit(plans, 3), plans)

    def test_injury_news_is_spaced_and_never_displaces_an_official_post(self):
        news = [{'key': 'news:NFL-1:7:out', 'text': 'verified angle', 'target': NOW,
                 'deadline': NOW + timedelta(hours=2)}]
        first = {'a': pick('a', 'late')}
        plans = bp.plan(first, first, GAMES, NOW, {'posts': []}, news=news)
        self.assertIn(('news:NFL-1:7:out', 'news'), [(p[0], p[1]) for p in plans])
        self.assertTrue(all(b[3] - a[3] >= bp.SPACING for a, b in zip(plans, plans[1:])))
        due = NOW + timedelta(hours=1)
        tight = [('n', 'news', 'news', due, None), ('a', 'play', 'play', due + bp.SPACING, 'a')]
        self.assertEqual([p[0] for p in bp.fit_limit(tight, 1)], ['a'])


DISCORD_CONFIRMED = bp.discord_confirmed


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        # Most schedule tests are about cards, copy and queue room, not the
        # Discord-first gate; that gate has its own tests below.
        patcher = mock.patch.object(bp, 'discord_confirmed', return_value=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_play_never_reaches_x_without_a_confirmed_discord_receipt(self):
        # Audit Dec 14 #5: X was scheduled while Discord stayed pending; Buffer would post it regardless.
        due = NOW + timedelta(hours=1)
        fake, seen, stats = FakeBuffer(), [], {}
        with mock.patch.object(bp, 'discord_confirmed', DISCORD_CONFIRMED):
            result = bp.schedule([('a', 'play', 'text a', due, None)], 'ch-x', {'posts': []}, NOW,
                                 key='t', send=fake, log=seen.append, stats=stats)
        self.assertEqual(result['posts'], [])
        self.assertFalse(any('createPost' in c['query'] for c in fake.calls))
        self.assertTrue(any('no confirmed Discord receipt' in line for line in seen))
        self.assertFalse(DISCORD_CONFIRMED({'discord': {'state': 'pending'}}))
        self.assertFalse(DISCORD_CONFIRMED(None))
        self.assertTrue(DISCORD_CONFIRMED({'discord': {'state': 'sent', 'messageId': '1'}}))

    def test_a_play_with_a_carried_discord_receipt_is_scheduled_without_a_second_discord_send(self):
        due = NOW + timedelta(hours=1)
        prior = {'id': 'a', 'kind': 'buffer:play', 'bufferPostId': 'old', 'cancelledAt': '2026-09-26T12:00:00Z',
                 'queuedText': 'text a',
                 'socialStyleAudit': {'state': 'cancelled-private', 'needsRevision': True,
                                      'checkedAt': '2026-09-26T12:00:00Z'},
                 'discord': {'state': 'sent', 'messageId': 'm1', 'sentAt': '2026-09-26T11:50:00Z'}}
        with mock.patch.object(bp, 'discord_confirmed', DISCORD_CONFIRMED):
            rows = bp.schedule([('a', 'play', 'text a', due, None)], 'ch-x', {'posts': [prior]}, NOW,
                               key='t', send=FakeBuffer(), log=lambda *_: None)['posts']
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[1]['bufferPostId'])
        self.assertEqual(rows[1]['discord']['messageId'], 'm1')
        self.assertEqual(rows[1]['discord']['state'], 'sent')

    def test_final_copy_is_refused_before_buffer_accepts_it(self):
        fake = FakeBuffer()
        due = NOW + timedelta(hours=1)
        seen = []
        posts = bp.schedule([('bad-dash', 'research', 'A — B', due, None),
                             ('bad-clock', 'play', 'the desk run is next', due, None)],
                            'ch-x', {'posts': []}, NOW, key='t', send=fake, log=seen.append)
        self.assertEqual(posts['posts'], [])
        self.assertFalse(fake.calls)
        self.assertEqual(sum('public voice check' in line for line in seen), 2)

    def test_playbook_only_on_new_x_plays_never_discord(self):
        fake = FakeBuffer()
        plans = [(kind, kind, f'{kind}\n@Playbook #NFL', NOW + timedelta(hours=1), None)
                 for kind in ('play', 'receipt', 'research', 'cashed', 'menu', 'conversation')]
        result = bp.schedule(plans, 'ch-x', {'posts': []}, NOW, key='t', send=fake, log=lambda *_: None)
        texts = [c['variables']['input']['text'] for c in fake.calls if 'createPost' in c['query']]
        self.assertTrue(any(t.startswith('play\n') and '@Playbook' in t for t in texts))
        self.assertTrue(all('@Playbook' not in t for t in texts if not t.startswith('play\n')))
        self.assertTrue(all('@Playbook' not in p['discord']['text'] for p in result['posts'] if 'discord' in p))
        self.assertTrue(all('discord' not in p for p in result['posts']
                            if p['kind'] not in ('buffer:play', 'buffer:research')))

    def test_scheduled_end_zone_research_keeps_its_td_lean_for_the_verified_followup(self):
        metadata = {'type': 'td-lean', 'player': 'Test Runner', 'athleteId': '77',
                    'gameId': 'NFL-1', 'league': 'NFL', 'kickoff': '2026-09-26T17:00:00Z'}
        with mock.patch('research_posts.planned_metadata', return_value=metadata):
            result = bp.schedule([('research:end-zone:2026-09-26', 'research', 'End-zone work',
                                   NOW + timedelta(hours=1), None)],
                                 'ch-x', {'posts': []}, NOW, key='t', send=FakeBuffer(), log=lambda *_: None)
        post = result['posts'][0]
        self.assertEqual(post['research'], metadata)
        self.assertEqual(post['discord']['destination'], 'research')

    def test_schedule_never_posts_a_play_without_its_card(self):
        fake = FakeBuffer()
        plans = [('a', 'play', 'text a', NOW + timedelta(hours=1), 'a'), ('b', 'play', 'text b', NOW + timedelta(hours=2), 'b')]
        seen = []
        log_book = bp.schedule(plans, 'ch-x', {'posts': []}, NOW, key='t', send=fake, opener=lambda url: url.endswith('/a.png'), log=seen.append)
        self.assertEqual([p['id'] for p in log_book['posts']], ['a'], 'b waits for its card')
        self.assertTrue(log_book['posts'][0]['card'])
        self.assertEqual(log_book['posts'][0]['kind'], 'buffer:play')
        self.assertEqual(log_book['posts'][0]['cardTheme'], 'legacy')
        self.assertEqual(log_book['posts'][0]['discord'], {
            'state': 'pending', 'text': 'text a\n\n21+ only', 'readyAt': '2026-09-26T13:15:00Z',
            'image': 'https://keenkooks.com/data/cards/a.png'})
        inputs = [c['variables']['input'] for c in fake.calls if 'createPost' in c['query']]
        self.assertEqual(len(inputs), 1)
        self.assertEqual(inputs[0]['assets'], [{'image': {'url': 'https://keenkooks.com/data/cards/a.png'}}])
        self.assertFalse(inputs[0]['needsApproval'])
        self.assertTrue(any('b waits' in line for line in seen))
        text_only = bp.schedule([('r', 'recap', 'text r', NOW + timedelta(hours=1), None)], 'ch-x', {'posts': []}, NOW, key='t', send=FakeBuffer(), log=lambda *_: None)
        self.assertEqual([p['id'] for p in text_only['posts']], ['r'], 'a post with no card key at all (by hand) still goes')
        self.assertEqual(text_only['posts'][0]['cardTheme'], 'none')
        self.assertNotIn('discord', text_only['posts'][0])

    def test_a_new_card_can_bypass_a_cached_canonical_404(self):
        canonical = 'https://keenkooks.com/data/cards/result.png'
        seen = []
        def opener(url):
            seen.append(url)
            return '?' in url
        live = bp.live_card_url('result', opener=opener)
        self.assertEqual(seen[0], canonical)
        self.assertTrue(live.startswith(canonical + '?v='))
        fake = FakeBuffer()
        with mock.patch.object(bp, 'ticket_art_live', return_value=True):
            rows = bp.schedule([('receipt:day:test', 'receipt', 'Final', NOW + timedelta(hours=1), 'result')],
                               'x', {'posts': []}, NOW, key='t', send=fake, opener=opener,
                               log=lambda *_: None)['posts']
        self.assertEqual(rows[0]['cardKey'], 'result')
        created = next(call for call in fake.calls if 'createPost' in call['query'])
        self.assertEqual(created['variables']['input']['assets'][0]['image']['url'], live)

    def test_current_football_daily_receipt_mirrors_to_plays(self):
        now = datetime(2026, 11, 16, 12, 0, tzinfo=timezone.utc)
        key = 'receipt:day:2026-11-15'
        card = 'receipt-day-2026-11-15'
        text = 'Sunday: 0-3.\n\n21+ only'
        verified = {'key': key, 'text': text, 'card': card, 'pickIds': ['football']}
        with mock.patch.object(bp.receipts, 'ready', return_value=[verified]), \
                mock.patch.object(bp, 'ticket_art_live', return_value=True), \
                mock.patch.object(bp, 'plain_art_live', return_value=True):
            rows = bp.schedule([(key, 'receipt', text, now + bp.SOON, card)], 'ch-x',
                               {'posts': []}, now, key='t', send=FakeBuffer(),
                               opener=lambda _: True)['posts']
        self.assertTrue(rows[0]['fullDailyRecap'])
        self.assertEqual(rows[0]['discord']['destination'], 'plays')
        self.assertEqual(rows[0]['resultPickIds'], ['football'])

    def test_schedule_routes_pregame_tickets_to_plays_without_changing_their_record_kind(self):
        due = NOW + timedelta(hours=1)
        plans = [('p', 'play', 'Play', due, None), ('cashed:p', 'cashed', 'Win', due + bp.SPACING, None),
                 ('ladder-loss:p', 'cashed', 'Loss', due + 2 * bp.SPACING, None),
                 ('r', 'research', 'Research', due + 3 * bp.SPACING, None),
                 ('community:owner', 'play', 'Owner ticket', due + 4 * bp.SPACING, None)]
        log_book = {'posts': [{'id': 'p', 'kind': 'buffer:play', 'sentAt': '2026-09-26T11:00:00Z',
                               'tweetId': '1234567890123456789'}]}
        rows = bp.schedule(plans, 'ch-x', log_book, NOW, key='t', send=FakeBuffer(), log=lambda *_: None,
                           items={'community:owner': {'personalTicket': True}})['posts']
        self.assertLess(next(i for i,r in enumerate(rows) if r['id']=='community:owner'),
                        next(i for i,r in enumerate(rows) if r['id']=='r'))
        by_id = {r['id']:r for r in rows}
        rows = [by_id[key] for key, *_ in plans]
        self.assertEqual(rows[0]['discord'].get('destination'), None)
        self.assertNotIn('destination', rows[1]['discord'])
        self.assertNotIn('discord', rows[2])
        self.assertEqual(rows[3]['discord']['destination'], 'research')
        self.assertNotIn('readyAt', rows[3]['discord'], 'research must wait for confirmed X delivery')
        self.assertEqual((rows[4]['kind'], rows[4]['discord']['destination']), ('buffer:community', 'plays'))
        self.assertEqual(rows[4]['discord']['communityType'], 'ticket')

    def test_x_result_recovery_reuses_confirmed_discord_result_receipt(self):
        due = NOW + timedelta(hours=1)
        log_book = {'posts': [{
            'id': 'p', 'kind': 'buffer:play', 'sentAt': '2026-09-26T11:00:00Z',
            'tweetId': '1234567890123456789',
            'discord': {'state': 'sent', 'result': {
                'state': 'sent', 'sentAt': '2026-09-26T11:15:00Z',
                'messageId': 'discord-result-1', 'text': 'Original confirmed result'}},
        }]}
        rows = bp.schedule([('cashed:p', 'cashed', 'Recovered X result', due, None)],
                           'ch-x', log_book, NOW, key='t', send=FakeBuffer(),
                           log=lambda *_: None)['posts']
        result = rows[-1]
        self.assertEqual(result['quoteSourceId'], 'p')
        self.assertEqual(result['discordResultSourceId'], 'p')
        self.assertEqual(result['discord']['state'], 'sent')
        self.assertEqual(result['discord']['messageId'], 'discord-result-1')
        self.assertEqual(result['discord']['destination'], 'plays')
        self.assertTrue(result['discord']['reusedResultReceipt'])

    def test_an_ambiguous_create_answer_leaves_a_row_that_blocks_a_second_submission(self):
        # Audit Dec 14 #2: a lost createPost answer used to leave no row, so the next plan sent it again.
        import urllib.error
        due = NOW + timedelta(hours=1)
        for failure in ((502, b'Bad Gateway'), urllib.error.URLError('timed out'), (200, b'{"data": {"createPo')):
            fake = FakeBuffer()

            def send(url, body, headers, failure=failure):
                if 'createPost' in body['query']:
                    fake.calls.append(body)
                    if isinstance(failure, Exception):
                        raise failure
                    return failure
                return fake(url, body, headers)

            stats, seen = {}, []
            log_book = bp.schedule([('a', 'play', 'text a', due, None)], 'ch-x', {'posts': []}, NOW,
                                   key='t', send=send, log=seen.append, stats=stats)
            rows = log_book['posts']
            self.assertEqual([r['id'] for r in rows], ['a'], failure)
            self.assertNotIn('bufferPostId', rows[0])
            self.assertNotIn('discord', rows[0], 'no Discord release for a post in doubt')
            self.assertIn('reconcile', rows[0]['bufferUncertain']['needs'])
            self.assertEqual(stats['uncertain'], ['a'])
            self.assertEqual(sum('createPost' in c['query'] for c in fake.calls), 1)
            self.assertEqual(bp.pending_scheduled(log_book, NOW), 0)
            fresh = bp.plan({'a': pick('a')}, {}, GAMES, NOW, {'posts': []}, log=lambda *_: None)
            again = bp.plan({'a': pick('a')}, {}, GAMES, NOW, log_book, log=lambda *_: None)
            self.assertIn('a', [row[0] for row in fresh])
            self.assertNotIn('a', [row[0] for row in again], 'never resubmitted before reconciliation')

    def test_a_definite_create_refusal_still_leaves_no_row(self):
        stats = {}
        rows = bp.schedule([('a', 'play', 'text a', NOW + timedelta(hours=1), None)], 'ch-x', {'posts': []}, NOW,
                           key='t', send=FakeBuffer(fail_create=True), log=lambda *_: None, stats=stats)['posts']
        self.assertEqual(rows, [])
        self.assertNotIn('uncertain', stats)

    def test_official_schedule_uses_protected_delivery_lane_after_trial_end(self):
        now = bp.quota.BUFFER_TEMP_END + timedelta(days=1)
        due = now + timedelta(hours=1)
        with mock.patch.object(bp, 'create_post', return_value='buffer-id') as create:
            rows = bp.schedule([('official', 'play', 'Player over 2.5 receptions (-110, FanDuel)', due, None)],
                               'ch-x', {'posts': []}, now, key='t', send=FakeBuffer(),
                               log=lambda *_: None)['posts']
        self.assertEqual([row['id'] for row in rows], ['official'])
        self.assertTrue(create.call_args.kwargs['essential'])

    def test_nba_submission_retimes_expired_slot_without_crowding_queue(self):
        now = datetime(2026, 11, 24, 18, tzinfo=timezone.utc)
        attempt_at = now + timedelta(minutes=4)
        occupied_at = now + timedelta(minutes=6)
        guid = 'NBA-reviewed-test'
        book = {'posts': [{'id': 'occupied', 'bufferPostId': 'queued', 'dueAt': bp.stamp(occupied_at)}]}
        play = {'id': guid, 'kickoff': bp.stamp(now + timedelta(hours=2))}
        plan = [(guid, 'nba-trial', 'Anthony Davis over 21.5 points (-111, DraftKings)',
                 now + timedelta(minutes=2), None)]
        with mock.patch.object(bp.receipts, 'current_results_hold', return_value=None), \
             mock.patch('nba_trial_runtime.public_rows', return_value=[play]), \
             mock.patch('nba_trial_runtime.reserve_delivery', return_value=True) as reserve, \
             mock.patch.object(bp, 'create_post', return_value='new') as create:
            bp.schedule(plan, 'x', book, now, clock=lambda: attempt_at, log=lambda *_: None)
        reserve.assert_called_once_with(guid, attempt_at)
        self.assertEqual(create.call_args.args[2], occupied_at + bp.post_windows.play_gap(guid))

    def test_card_theme_is_resolved_before_buffer_accepts_the_post(self):
        fake = FakeBuffer()
        plan = [('a', 'play', 'text', NOW + timedelta(hours=1), 'a')]
        with mock.patch.object(bp.pick_card, 'card_theme', side_effect=RuntimeError('bad theme')):
            result = bp.schedule(plan, 'ch-x', {'posts': []}, NOW, key='t', send=fake,
                                 opener=lambda *_: True, log=lambda *_: None)
        self.assertEqual(result['posts'][0]['cardTheme'], 'legacy')
        self.assertTrue(result['posts'][0]['bufferPostId'])

    def test_free_queue_preserves_three_places_and_defers_at_ten(self):
        queued = [{'id': str(i), 'bufferPostId': str(i), 'dueAt': (NOW + timedelta(hours=2)).isoformat()}
                  for i in range(7)]
        plans = [('optional', 'research', 'research', NOW + timedelta(hours=1), None),
                 ('official', 'play', 'play', NOW + timedelta(hours=1), None),
                 ('receipt', 'receipt', 'receipt', NOW + timedelta(hours=1), None)]
        fake = FakeBuffer()
        result = bp.schedule(plans, 'x', {'posts': queued}, NOW, key='t', send=fake, log=lambda *_: None)
        self.assertEqual([p['id'] for p in result['posts'][7:]], ['official', 'receipt'])
        full = {'posts': queued + [{'id': 'last', 'bufferPostId': 'last', 'dueAt': (NOW + timedelta(hours=2)).isoformat()}]}
        stats = {}
        bp.schedule(plans, 'x', full, NOW, key='t', send=fake, stats=stats, log=lambda *_: None)
        self.assertEqual(stats['officialNotScheduled'], 0, 'future deferral is not a missed target')
        stats = {}
        bp.schedule(plans, 'x', full, NOW + timedelta(minutes=35), key='t', send=fake, stats=stats,
                    items={'official': {'league': 'CFB', 'kickoff': '2026-09-26T14:00:00Z'}}, log=lambda *_: None)
        self.assertEqual(stats['officialNotScheduled'], 1, 'the original target has now passed')

    def test_regular_nba_uses_play_reserve_playbook_and_discord_lead(self):
        now=datetime(2026,10,28,19,tzinfo=timezone.utc)
        due=now+timedelta(minutes=20)
        queued=[{'id':str(i),'bufferPostId':str(i),'dueAt':(now+timedelta(hours=1)).isoformat()} for i in range(7)]
        plan=[('NBA-new','nba-trial','NBA Picks\nBoston at Detroit\nOVER 221.5 (-110, DraftKings)\nBoth rotations are unchanged.\n#NBA',due,'nba-new')]
        with mock.patch('nba_trial_runtime.reserve_delivery',return_value=True), \
             mock.patch.object(bp,'ticket_art_live',return_value=True), \
             mock.patch.object(bp,'plain_art_live',return_value=True):
            result=bp.schedule(plan,'x',{'posts':queued},now,key='t',send=FakeBuffer(),opener=lambda *_:True,log=lambda *_:None)
        self.assertEqual(len(result['posts']),8)
        entry=result['posts'][-1]
        self.assertTrue(entry['nbaPick'])
        self.assertIn('@Playbook',entry['queuedText'])
        self.assertNotIn('@Playbook',entry['discord']['text'])
        self.assertEqual(entry['discord']['destination'],'plays')
        self.assertEqual(entry['discord']['readyAt'],bp.gates.stamp(due-bp.DISCORD_PLAY_LEAD))
        # From Dec 2 the whole card reaches Discord at once; only X is spread out.
        late=datetime(2026,12,3,17,20,tzinfo=timezone.utc)
        self.assertEqual(bp.post_windows.nba_discord_ready(late,late+timedelta(minutes=85)),late)
        self.assertTrue(entry['discord']['image'].endswith('/nba-new.png'))
        self.assertFalse(bp.essential_kind('nba-trial',NOW))

    def test_post_cutover_play_waits_for_verified_ticket_image(self):
        due = datetime(2026, 10, 9, 22, 0, tzinfo=timezone.utc)
        plan = [('old-announcement', 'play', 'Iowa OVER 41.5', due, 'old-announcement')]
        fake, notes = FakeBuffer(), []
        with mock.patch.object(bp, 'ticket_art_live', return_value=False):
            result = bp.schedule(plan, 'x', {'posts': []}, due - timedelta(hours=2),
                                 key='t', send=fake, opener=lambda *_: True,
                                 items={'old-announcement': {'publishedAt': '2026-10-08T14:00:00Z'}},
                                 log=notes.append)
        self.assertEqual(result['posts'], [])
        self.assertFalse(fake.calls)
        self.assertTrue(any('not Kitchen Ticket' in note for note in notes))
        with mock.patch.object(bp, 'ticket_art_live', return_value=True):
            result = bp.schedule(plan, 'x', {'posts': []}, due - timedelta(hours=2),
                                 key='t', send=fake, opener=lambda *_: True,
                                 items={'old-announcement': {'publishedAt': '2026-10-08T14:00:00Z'}},
                                 log=notes.append)
        self.assertEqual(result['posts'][0]['cardTheme'], 'ticket')

    def test_approved_projection_sheet_uses_its_own_renderer(self):
        due = datetime(2026, 10, 18, 14, 0, tzinfo=timezone.utc)
        for guid, kind, card, accepted in [
            ('sheet:NFL:2026-10-18', 'sheet', 'sheet-nfl-2026-10-18', True),
            ('sheet:CFB:2026-10-17', 'sheet', 'sheet-cfb-2026-10-17', True),
            ('sheet:NFL:2026-10-18', 'play', 'sheet-nfl-2026-10-18', False),
            ('sheet:NFL:2026-10-18', 'sheet', 'old-announcement', False),
            ('unrelated', 'sheet', 'sheet-nfl-2026-10-18', False),
            ('receipt:day:2026-10-17', 'receipt', 'receipt-day-2026-10-17', False),
        ]:
            with self.subTest(guid=guid, kind=kind, card=card):
                fake = FakeBuffer()
                with mock.patch.object(bp, 'ticket_art_live', return_value=False):
                    result = bp.schedule([(guid, kind, 'Save this projection sheet', due, card)],
                                         'x', {'posts': []}, due - timedelta(hours=2),
                                         key='t', send=fake, opener=lambda *_: True, log=lambda *_: None)
                self.assertEqual(bool(result['posts']), accepted)
        fake = FakeBuffer()
        result = bp.schedule([('sheet:NFL:2026-10-18', 'sheet', 'Save this projection sheet', due,
                               'sheet-nfl-2026-10-18')], 'x', {'posts': []}, due - timedelta(hours=2),
                             key='t', send=fake, opener=lambda *_: False, log=lambda *_: None)
        self.assertEqual(result['posts'], [], 'the sheet still requires a live image')

    def test_live_ticket_probe_requires_the_png_theme_marker(self):
        import pick_card
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'card.png'
            legacy = b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' + b'0' * 17
            path.write_bytes(legacy)
            with mock.patch.object(bp.urllib.request, 'urlopen', return_value=io.BytesIO(legacy)):
                self.assertFalse(bp.ticket_art_live('https://example.test/card.png'))
            pick_card.mark_png_theme(path)
            with mock.patch.object(bp.urllib.request, 'urlopen', return_value=io.BytesIO(path.read_bytes())):
                self.assertTrue(bp.ticket_art_live('https://example.test/card.png'))

    def test_no_after_cutover_image_category_sends_legacy_art(self):
        due = datetime(2026, 10, 9, 13, 30, tzinfo=timezone.utc)
        for kind in ('receipt', 'research', 'cashed'):
            with self.subTest(kind=kind), mock.patch.object(bp, 'ticket_art_live', return_value=False):
                fake = FakeBuffer()
                rows = bp.schedule([(f'{kind}:fixture', kind, 'A public update', due, f'{kind}:fixture')],
                                   'x', {'posts': []}, due - timedelta(hours=1), key='t', send=fake,
                                   opener=lambda *_: True, log=lambda *_: None)['posts']
                self.assertEqual(rows, [])
                self.assertFalse(fake.calls)

    def test_theme_label_uses_the_artifacts_publication(self):
        with mock.patch.object(bp.pick_card, 'FELT_FROM', '2026-09-26T08:00:00-04:00'):
            result = bp.schedule([('a', 'play', 'a', NOW + timedelta(hours=2), 'a')], 'x', {'posts': []},
                                 NOW, key='t', send=FakeBuffer(), opener=lambda *_: True,
                                 items={'a': {'publishedAt': '2026-09-25T12:00:00Z'}}, log=lambda *_: None)
        self.assertEqual(result['posts'][0]['cardTheme'], 'felt')

    def test_community_receipts_are_routed_to_the_wins_channel(self):
        result = bp.schedule([('community:model-slip', 'community', 'MODEL COOKED',
                               NOW + timedelta(hours=1), None)],
                             'ch-x', {'posts': []}, NOW, key='t', send=FakeBuffer(), log=lambda *_: None,
                             items={'community:model-slip': {'communityResult': True, 'result': 'win',
                                                             'settledAt': NOW.isoformat()}})
        self.assertEqual(result['posts'][0]['discord'], {
            'state': 'pending', 'text': 'MODEL COOKED\n\n21+ only', 'destination': 'wins', 'communityType': 'result'})

    def test_owner_ticket_cannot_be_mislabeled_as_an_official_play(self):
        result = bp.schedule([('community:boosted-mnf:2026-10-05-atl-no', 'play', 'Owner ticket',
                               NOW + timedelta(hours=1), None)],
                             'ch-x', {'posts': []}, NOW, key='t', send=FakeBuffer(), log=lambda *_: None,
                             items={'community:boosted-mnf:2026-10-05-atl-no': {'personalTicket': True}})
        post = result['posts'][0]
        self.assertEqual(post['kind'], 'buffer:community')
        self.assertEqual(post['discord']['destination'], 'plays')
        # Site, then Discord, then X: the pregame ticket is ready for Plays & Results before its X slot.
        self.assertIn('readyAt', post['discord'])
        self.assertLessEqual(bp.gates.when(post['discord']['readyAt']), NOW + timedelta(hours=1))

    def test_cancelled_discord_first_play_gets_a_public_pull_update(self):
        fake = FakeBuffer()
        entry = {'id': 'a', 'bufferPostId': 'bp-a', 'dueAt': '2026-09-26T17:00:00Z',
                 'discord': {'state': 'sent', 'text': 'POTD: Player over 49.5'}}
        log_book = {'posts': [entry]}
        bp.cancel_closed({'a'}, log_book, NOW, key='t', send=fake, log=lambda *_: None)
        self.assertEqual(entry['discord']['followup']['state'], 'pending')
        self.assertIn('stays in the public record', entry['discord']['followup']['text'])

    def test_reconcile_records_the_x_link_or_the_error_once(self):
        fake = FakeBuffer()
        log_book = {'posts': [{'id': 'a', 'bufferPostId': 'bp-sent', 'dueAt': '2026-09-26T11:00:00Z'},
                              {'id': 'b', 'bufferPostId': 'bp-err', 'dueAt': '2026-09-26T11:00:00Z'},
                              {'id': 'c', 'bufferPostId': 'bp-later', 'dueAt': '2026-09-26T14:00:00Z'},
                              {'id': 'd', 'bufferPostId': 'bp-gone', 'dueAt': '2026-09-26T11:00:00Z', 'cancelledAt': '2026-09-26T10:00:00Z'},
                              {'id': 'e', 'bufferPostId': 'bp-pending', 'dueAt': '2026-09-26T11:30:00Z'}]}
        failed = bp.reconcile(log_book, NOW, key='t', send=fake, log=lambda *_: None)
        a, b, c, d, e = log_book['posts']
        self.assertEqual((a['tweetId'], a['link'], a['sentAt']), ('123', 'https://twitter.com/keenkooks/status/123', '2026-09-26T11:00:09.000Z'))
        self.assertEqual(b['error'], 'X refused the post')
        self.assertEqual([f['id'] for f in failed], ['b'])
        self.assertNotIn('sentAt', c)
        self.assertNotIn('sentAt', d)
        self.assertNotIn('sentAt', e, 'still scheduled: asked again next run')
        asked = [call['variables']['id'] for call in fake.calls if 'post(input' in call['query']]
        self.assertEqual(asked, ['bp-sent', 'bp-err', 'bp-pending'], 'future and cancelled posts are not asked about')
        bp.reconcile(log_book, NOW, key='t', send=fake, log=lambda *_: None)
        asked = [call['variables']['id'] for call in fake.calls if 'post(input' in call['query']]
        self.assertEqual(asked[3:], [], 'repeated checks inside the polling interval are skipped')
        bp.reconcile(log_book, NOW + timedelta(minutes=15), key='t', send=fake, log=lambda *_: None)
        asked = [call['variables']['id'] for call in fake.calls if 'post(input' in call['query']]
        self.assertEqual(asked[3:], ['bp-pending'], 'only the unresolved post is checked again')

    def test_confirmed_public_post_survives_future_local_due_time(self):
        now = bp.gates.PUBLIC_PLAYS_STAND_FROM
        entry = dict(id='original', bufferPostId='provider', dueAt=(now + timedelta(minutes=10)).isoformat())
        with mock.patch.object(bp, 'graphql', return_value={'post': {'status': 'sent'}}), \
                mock.patch.object(bp, 'delete_post') as delete:
            bp.cancel_closed({'original'}, {'posts': [entry]}, now, log=lambda *args: None)
        delete.assert_not_called()
        self.assertNotIn('cancelledAt', entry)
        self.assertNotIn('discord', entry)

    def test_cancel_closed_deletes_only_future_scheduled_posts(self):
        fake = FakeBuffer()
        log_book = {'posts': [{'id': 'a', 'bufferPostId': 'bp1', 'dueAt': '2026-09-26T14:00:00Z'},
                              {'id': 'b', 'bufferPostId': 'bp2', 'dueAt': '2026-09-26T11:00:00Z'},
                              {'id': 'c', 'bufferPostId': None}]}
        bp.cancel_closed({'a', 'b', 'c'}, log_book, NOW, key='t', send=fake, log=lambda *_: None)
        deleted = [c['variables']['id'] for c in fake.calls if 'deletePost' in c['query']]
        self.assertEqual(deleted, ['bp1'], 'only the post that has not gone out yet')
        self.assertIn('cancelledAt', log_book['posts'][0])
        self.assertNotIn('cancelledAt', log_book['posts'][1])


if __name__ == '__main__':
    unittest.main()
