import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import release_queue
import run
import x_post


NOW = datetime(2026, 10, 11, 12, 0, tzinfo=timezone.utc)


class ReleaseQueueTests(unittest.TestCase):
    def test_tiered_best_bet_recovers_real_caption_without_legacy_flags(self):
        now = datetime(2026, 11, 17, 18, 0, tzinfo=timezone.utc)
        pick = {'id': 'CFB-tiered-spread', 'title': 'Ohio -10',
                'status': 'active', 'favorite': False, 'modelLean': False,
                'marketType': 'spread', 'line': -10, 'direction': 'home',
                'gameIds': ['CFB-game'], 'book': 'BetMGM', 'odds': -108,
                'lane': 'best_bet', 'selectionPolicy': run.gates.TIER_POLICY,
                'stakingPolicy': run.gates.staking.CURRENT_VERSION, 'riskUnits': 1,
                'expiresAt': '2026-11-17T22:30:00Z',
                'probabilityAtPublication': {'chance': .523, 'breakEven': .519}}
        game = {'id': 'CFB-game', 'league': 'CFB', 'kickoff': '2026-11-18T00:00:00Z',
                'away': {'id': '1', 'name': 'Ball State'}, 'home': {'id': '2', 'name': 'Ohio'}}
        reason = 'Ohio has won its last 17 home games.'
        with tempfile.TemporaryDirectory() as folder:
            conf = Path(folder)
            row = {'id': pick['id'], 'pick': pick, 'reason': reason,
                   'artifactState': 'recovery-needed', 'caption': None,
                   'card': str(conf / 'card.png')}
            release_queue.save(conf, {'plays': [row]})
            def render(*args):
                Path(args[-1]).write_bytes(b'\x89PNG\r\n\x1a\nrecovered')
            with mock.patch.object(run, 'CONF', conf), \
                    mock.patch.object(x_post, 'load_log', return_value={'posts': []}), \
                    mock.patch.object(run, 'render_private_play_card', side_effect=render):
                result = run.recover_private_release_artifacts(
                    row, SimpleNamespace(first={}, latest={}), {game['id']: game}, now)
            self.assertEqual(result['artifactState'], 'ready')
            self.assertIn('Ohio -10', result['caption'])
            self.assertIn(reason, result['caption'])
            self.assertEqual(result['pick'], pick)
            import feed
            self.assertTrue(feed.postable(pick))
            for changes in ({'lane': 'research'}, {'selectionPolicy': None}, {'riskUnits': 2}):
                self.assertFalse(feed.postable(dict(pick, **changes)))
            for changes in ({'expiresAt': '2026-11-17T17:00:00Z'}, {'status': 'settled'}):
                with self.assertRaises(x_post.Refused):
                    x_post.refuse(dict(pick, **changes), game, {'posts': []}, now)
            with self.assertRaises(x_post.Refused):
                x_post.refuse(pick, game, {'posts': [{'id': pick['id']}]}, now)

    def test_withdrawal_retains_original_admission_and_reason_privately(self):
        with tempfile.TemporaryDirectory() as folder:
            conf = Path(folder)
            original = {'id':'held','pick':{'line':-10,'odds':-110},'caption':None}
            release_queue.save(conf,{'plays':[original,{'id':'other'}]})
            release_queue.withdraw(conf,'held','Current projection fails the spread margin.',NOW)
            journal = conf/'pending/release-withdrawals.jsonl'
            event = json.loads(journal.read_text())
            self.assertEqual(event['admission'],original)
            self.assertEqual(event['reason'],'Current projection fails the spread margin.')
            self.assertEqual(event['checkedAt'],'2026-10-11T12:00:00Z')
            self.assertEqual(journal.stat().st_mode & 0o777,0o600)
            self.assertEqual(release_queue.load(conf),{'plays':[{'id':'other'}]})
            before = journal.read_bytes()
            release_queue.withdraw(conf,'other','New exact offer no longer matches.',NOW)
            self.assertTrue(journal.read_bytes().startswith(before))
            self.assertEqual(len(journal.read_text().splitlines()),2)

    def test_failed_withdrawal_receipt_cannot_erase_the_private_admission(self):
        with tempfile.TemporaryDirectory() as folder:
            original = {'plays':[{'id':'held','pick':{'line':-10}}]}
            release_queue.save(folder,original)
            with mock.patch.object(release_queue.os,'open',side_effect=OSError('disk full')):
                with self.assertRaises(OSError):
                    release_queue.withdraw(folder,'held','Exact quote expired.',NOW)
            self.assertEqual(release_queue.load(folder),original)

    def test_private_straight_withdrawal_rejects_the_same_old_capture(self):
        with tempfile.TemporaryDirectory() as folder:
            houston = {'id': 'houston-under', 'line': 70.5, 'odds': -110,
                       'quotedAt': '2026-10-11T11:18:00Z'}
            ticket = {'id': 'double', 'legs': [{'id': 'a'}, {'id': 'b'}]}
            release_queue.save(folder, {'plays': [
                {'id': houston['id'], 'pick': houston},
                {'id': ticket['id'], 'pick': ticket},
                {'id': 'public-straight', 'pick': {'id': 'public-straight'}, 'discordSentAt': 'earlier'},
            ]})
            release_queue.withdraw(folder, houston['id'], 'The sportsbook moved to 71.5.', NOW)
            release_queue.withdraw(folder, ticket['id'], 'Ticket window expired.', NOW)
            release_queue.withdraw(folder, 'public-straight', 'X recovery closed.', NOW)
            withdrawals = release_queue.withdrawn_straights(folder, NOW)
            self.assertEqual(withdrawals, {houston['id']: NOW})
            self.assertIn('captured again', release_queue.withdrawn_quote_refusal(houston, withdrawals))
            self.assertIsNone(release_queue.withdrawn_quote_refusal(
                dict(houston, quotedAt='2026-10-11T12:01:00Z'), withdrawals))
            self.assertIsNone(release_queue.withdrawn_quote_refusal(ticket, withdrawals))

    def test_new_price_replaces_only_an_unsent_held_straight(self):
        with tempfile.TemporaryDirectory() as folder:
            conf = Path(folder)
            old = {'id': 'play', 'quotedAt': '2026-10-11T11:10:00Z', 'odds': 110}
            held = {'id': 'play', 'kind': 'props', 'pick': old, 'held': True,
                    'heldAt': '2026-10-11T11:20:00Z', 'holdReason': 'price moved'}
            fresh = dict(old, odds=115, quotedAt='2026-10-11T11:25:00Z')

            def enqueue(pick):
                return release_queue.enqueue(conf, [('NFL', 'props', pick)], {}, [], conf, NOW)

            for field in ('discordSentAt', 'publicPath', 'releasedAt', 'scheduledAt', 'bufferPostId'):
                release_queue.save(conf, {'plays': [dict(held, **{field: 'exists'})]})
                self.assertEqual(enqueue(fresh), [])
            release_queue.save(conf, {'plays': [held]})
            self.assertEqual(enqueue(old), [])
            self.assertEqual(enqueue(dict(old, quotedAt='2026-10-11T11:19:00Z')), [])
            self.assertFalse(release_queue.withdrawal_path(conf).exists())
            self.assertEqual(enqueue(fresh), ['play'])
            self.assertEqual([row['pick'] for row in release_queue.load(conf)['plays']], [fresh])
            archived = json.loads(release_queue.withdrawal_path(conf).read_text())
            self.assertEqual(archived['admission'], held)
            latest = release_queue.withdrawn_straights(conf, NOW)
            self.assertIsNotNone(release_queue.withdrawn_quote_refusal(old, latest))
            self.assertIsNone(release_queue.withdrawn_quote_refusal(fresh, latest))

    def test_new_climb_rung_without_latest_row_is_marked_pending(self):
        rung = {'id': 'CFB-2026-W7-ladder-1017-c3s2-dk', 'title': '80/20 Climb #3 · Step 2'}
        ctx = SimpleNamespace(first={rung['id']: dict(rung, league='CFB', kind='parlays')}, latest={})

        run.mark_admitted_pending(ctx, [('CFB', 'parlays', rung)])

        self.assertTrue(rung['_pendingRelease'])
        self.assertTrue(ctx.first[rung['id']]['_pendingRelease'])
        self.assertTrue(ctx.latest[rung['id']]['_pendingRelease'])
        self.assertEqual(ctx.latest[rung['id']]['kind'], 'parlays')

    def test_released_card_archive_preserves_exact_png_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'private.png'
            original = b'\x89PNG\r\n\x1a\n' + b'private Kitchen Ticket bytes' * 8
            source.write_bytes(original)
            target = release_queue.archive_card(source, root, 'NFL-2026-W5-knox-over-12-5-recyds-dk')
            self.assertEqual(target.read_bytes(), original)
            self.assertEqual(target, root / 'data' / 'release-cards' /
                             'NFL-2026-W5-knox-over-12-5-recyds-dk.png')

    def test_admission_stays_private_and_merges_only_into_process_context(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            drafts = root / 'drafts'
            drafts.mkdir()
            (drafts / 'play.txt').write_text('The play\n\nA real reason.\n', encoding='utf-8')
            (drafts / 'play.png').write_bytes(b'\x89PNG\r\n\x1a\nprivate art')
            pick = {'id': 'play', 'title': 'Player over 20.5', 'odds': -110, 'book': 'DraftKings',
                    'gameIds': ['NFL-1'], 'publishedAt': '2026-10-11T12:00:00Z'}
            games = {'NFL-1': {'kickoff': '2026-10-11T17:00:00Z'}}
            added = release_queue.enqueue(root, [('NFL', 'props', pick)], {'play': 'A real reason.'},
                                          [{'id': 'play', 'decision': 'published', 'season': 2026}], drafts,
                                          NOW, games=games)
            self.assertEqual(added, ['play'])
            stored = release_queue.load(root)['plays'][0]
            self.assertNotIn('publishedAt', stored['pick'])
            self.assertEqual(stored['kickoffs'], ['2026-10-11T17:00:00Z'])
            self.assertTrue(Path(stored['card']).exists())
            ctx = SimpleNamespace(first={}, latest={}, now=NOW)
            release_queue.merge_context(ctx, root)
            self.assertTrue(ctx.first['play']['_pendingRelease'])
            self.assertEqual(ctx.first['play']['publishedAt'], '2026-10-11T12:00:00Z')

    def test_missing_private_card_stays_queued_for_five_minute_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            drafts = root / 'drafts'
            drafts.mkdir()
            (drafts / 'NFL-2026-W5-knox-over-12-5-recyds-dk.txt').write_text('Knox over 12.5\n', encoding='utf-8')
            pick = {'id': 'NFL-2026-W5-knox-over-12-5-recyds-dk', 'title': 'Dawson Knox OVER 12.5 receiving yards',
                    'odds': -110, 'book': 'DraftKings', 'gameIds': ['NFL-401872994']}
            messages = []
            added = release_queue.enqueue(root, [('NFL', 'props', pick)], {pick['id']: 'real reason'},
                                          [{'id': pick['id'], 'decision': 'published'}], drafts, NOW,
                                          games={'NFL-401872994': {'kickoff': '2026-10-13T00:15:00Z'}},
                                          log=messages.append)
            self.assertEqual(added, [pick['id']])
            stored = release_queue.load(root)['plays'][0]
            self.assertEqual(stored['artifactState'], 'recovery-needed')
            self.assertEqual(stored['artifactMissing'], ['card'])
            self.assertEqual(messages, [f"private admission queued for artifact recovery: {pick['id']}: missing card"])

    def test_missing_caption_and_card_are_both_kept_visible_for_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            drafts = root / 'drafts'
            drafts.mkdir()
            pick = {'id': 'play', 'title': 'Packers MONEYLINE', 'marketType': 'moneyline',
                    'odds': -108, 'book': 'DraftKings', 'gameIds': ['NFL-1']}
            added = release_queue.enqueue(root, [('NFL', 'gamePicks', pick)], {'play': 'Verified injury reason.'},
                                          [{'id': 'play', 'decision': 'published'}], drafts, NOW,
                                          games={'NFL-1': {'kickoff': '2026-10-11T17:00:00Z'}}, log=lambda *_: None)
            self.assertEqual(added, ['play'])
            stored = release_queue.load(root)['plays'][0]
            self.assertIsNone(stored['caption'])
            self.assertEqual(stored['artifactMissing'], ['card', 'caption'])
            self.assertEqual(stored['kickoffs'], ['2026-10-11T17:00:00Z'])

    def test_five_minute_worker_rebuilds_missing_artifacts_and_clears_recovery_state(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            key = 'play'
            pick = {'id': key, 'title': 'Packers MONEYLINE', 'marketType': 'moneyline',
                    'odds': -108, 'book': 'DraftKings', 'gameIds': ['NFL-1']}
            card = release_queue.cards(root) / f'{key}.png'
            release_queue.save(root, {'plays': [{'id': key, 'league': 'NFL', 'kind': 'gamePicks',
                                                 'pick': pick, 'reason': 'Verified injury reason.',
                                                 'caption': None, 'card': str(card),
                                                 'artifactState': 'recovery-needed'}]})
            game = {'id': 'NFL-1', 'league': 'NFL', 'kickoff': '2026-10-11T17:00:00Z',
                    'away': {'id': '1'}, 'home': {'id': '2'}}
            ctx = SimpleNamespace(first={}, latest={}, player_team={})

            def render(_key, _pick, _game, _games, _ctx, _now, target):
                Path(target).write_bytes(b'\x89PNG\r\n\x1a\nrecovered')

            with mock.patch.object(run, 'CONF', root), \
                    mock.patch.object(x_post, 'do_draft', return_value=('Full Send\nVerified injury reason.', pick, game)), \
                    mock.patch.object(run, 'render_private_play_card', side_effect=render):
                recovered = run.recover_private_release_artifacts(
                    release_queue.load(root)['plays'][0], ctx, {'NFL-1': game}, NOW)

            self.assertEqual(recovered['artifactState'], 'ready')
            self.assertEqual(recovered['artifactMissing'], [])
            self.assertIn('Verified injury reason.', recovered['caption'])
            self.assertTrue(card.is_file())

    def test_new_admission_not_yet_in_public_context_still_gets_a_private_draft(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            pick = {'id': 'NFL-2026-W5-knox-over-12-5-recyds-dk', 'title': 'Dawson Knox OVER 12.5 receiving yards',
                    'odds': -110, 'book': 'DraftKings', 'gameIds': ['NFL-401872994'], 'lane': 'best_bet'}
            game = {'id': 'NFL-401872994', 'league': 'NFL', 'kickoff': '2026-10-13T00:15:00Z',
                    'away': {'id': '2'}, 'home': {'id': '14'}}
            ctx = SimpleNamespace(first={}, latest={}, player_team={})
            status = {'x': {}}

            def draft(key, now, first, latest, games, out=None, reason=None):
                self.assertIn(pick['id'], first)
                self.assertEqual(reason, 'Bills injuries open targets for Johnson.')
                Path(out, f'{key}.txt').write_text('Book says 12.5. I say 20.\n', encoding='utf-8')
                return 'Book says 12.5. I say 20.', first[key], games['NFL-401872994']

            with mock.patch.object(run, 'CONF', root), mock.patch.object(x_post, 'load_log', return_value={'posts': []}), \
                    mock.patch.object(x_post, 'do_draft', side_effect=draft), \
                    mock.patch('pick_card.chrome_path', return_value=None):
                run.drafts(NOW.astimezone(run.EASTERN), NOW, ctx, {'NFL-401872994': game}, [], status,
                           admitted=[('NFL', 'props', pick)],
                           reasons={pick['id']: 'Bills injuries open targets for Johnson.'})
            self.assertTrue((root / 'x-drafts' / f"{pick['id']}.txt").is_file())
            self.assertEqual(status['x']['drafted'], 1)

    def test_new_admission_uses_its_verified_reason_before_the_public_reason_store_exists(self):
        pick = {'id': 'NFL-2026-W5-knox-over-12-5-recyds-dk',
                'title': 'Dawson Knox OVER 12.5 receiving yards', 'lane': 'hot_plate',
                'favorite': True, 'status': 'active', 'odds': -109, 'book': 'DraftKings',
                'line': 12.5, 'projection': 19.4, 'market': 'recYds', 'marketType': 'player',
                'athleteId': '3930086', 'gameIds': ['NFL-401872994'],
                'probabilityAtPublication': {'chance': .55, 'breakEven': .522, 'calibrated': True}}
        game = {'id': 'NFL-401872994', 'league': 'NFL', 'kickoff': '2026-10-13T00:15:00Z',
                'away': {'id': '2', 'name': 'Bills'}, 'home': {'id': '14', 'name': 'Rams'}}
        reason = 'Buffalo ruled a starting receiver out, opening more short targets.'
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(x_post, 'load_log', return_value={'posts': []}), \
                mock.patch.object(x_post, 'load_reasons', return_value={}):
            text, _, _ = x_post.do_draft(pick['id'], NOW, {pick['id']: pick}, {pick['id']: pick},
                                         {'NFL-401872994': game}, out=Path(folder), reason=reason)
            self.assertIn(reason, text)
            self.assertTrue((Path(folder) / f"{pick['id']}.txt").is_file())

    def test_draft_without_supplied_reason_validates_the_saved_reason_it_renders(self):
        # Audit Dec 14 #10: do_draft() used to guard with reason=None and refuse a valid saved reason.
        pick = {'id': 'NFL-2026-W5-knox-over-12-5-recyds-dk',
                'title': 'Dawson Knox OVER 12.5 receiving yards', 'lane': 'hot_plate',
                'favorite': True, 'status': 'active', 'odds': -109, 'book': 'DraftKings',
                'line': 12.5, 'projection': 19.4, 'market': 'recYds', 'marketType': 'player',
                'athleteId': '3930086', 'gameIds': ['NFL-401872994'],
                'probabilityAtPublication': {'chance': .55, 'breakEven': .522, 'calibrated': True}}
        game = {'id': 'NFL-401872994', 'league': 'NFL', 'kickoff': '2026-10-13T00:15:00Z',
                'away': {'id': '2', 'name': 'Bills'}, 'home': {'id': '14', 'name': 'Rams'}}
        reason = 'Buffalo ruled a starting receiver out, opening more short targets.'
        games = {'NFL-401872994': game}
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(x_post, 'load_log', return_value={'posts': []}):
            with mock.patch.object(x_post, 'load_reasons', return_value={pick['id']: reason}):
                text, _, _ = x_post.do_draft(pick['id'], NOW, {pick['id']: pick}, {pick['id']: pick},
                                             games, out=Path(folder))
            self.assertIn(reason, text)
            with mock.patch.object(x_post, 'load_reasons', return_value={}), \
                    self.assertRaisesRegex(x_post.Refused, 'no supporting reason'):
                x_post.do_draft(pick['id'], NOW, {pick['id']: pick}, {pick['id']: pick}, games, out=Path(folder))

    def test_update_and_remove_are_atomic_state_transitions(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            target = release_queue.path(root)
            target.parent.mkdir(parents=True)
            target.write_text(json.dumps({'plays': [{'id': 'one'}, {'id': 'two'}]}), encoding='utf-8')
            release_queue.update(root, 'one', discordSentAt='now')
            self.assertEqual(release_queue.load(root)['plays'][0]['discordSentAt'], 'now')
            release_queue.remove(root, 'one')
            self.assertEqual([row['id'] for row in release_queue.load(root)['plays']], ['two'])

    def test_caption_guard_reopens_once_per_caption_implementation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            release_queue.save(root, {'plays': [
                {'id': 'old-caption', 'held': True, 'heldAt': 'earlier',
                 'holdReason': 'caption guard', 'caption': 'Reasonless caption'},
                {'id': 'same-version', 'held': True, 'holdReason': 'caption guard',
                 'captionGuardVersion': 'v2', 'caption': 'Still invalid'},
                {'id': 'hard-news', 'held': True, 'holdReason': 'starter ruled out',
                 'caption': 'Do not reopen'},
            ]})
            messages = []
            self.assertEqual(release_queue.retry_caption_guards(root, 'v2', messages.append), ['old-caption'])
            rows = {row['id']: row for row in release_queue.load(root)['plays']}
            self.assertFalse(rows['old-caption']['held'])
            self.assertIsNone(rows['old-caption']['caption'])
            self.assertEqual(rows['old-caption']['captionGuardVersion'], 'v2')
            self.assertTrue(rows['same-version']['held'])
            self.assertTrue(rows['hard-news']['held'])
            self.assertEqual(release_queue.retry_caption_guards(root, 'v2', messages.append), [])

    def test_a_ticket_held_on_old_leg_news_is_checked_once_under_the_new_rule(self):
        with tempfile.TemporaryDirectory() as folder:
            stored = {'selectionMethod': 'stored-price-ticket-v1'}
            held = {'held': True, 'heldAt': 'x', 'precheckedAt': 'x', 'holdReason': 'its Rams +5.5 leg: verified availability report: center out'}
            release_queue.save(folder, {'plays': [
                dict(held, id='ticket', pick=stored),
                dict(held, id='checked', pick=stored, ticketNewsVersion='v2'),
                dict(held, id='other-kind', pick={'selectionMethod': 'sourced-fun-ticket-review-v1'}),
                dict(held, id='caption', pick=stored, holdReason='caption guard')]})
            with mock.patch.object(run, 'CONF', Path(folder)), mock.patch.object(run, 'TICKET_NEWS_VERSION', 'v2'):
                release_queue.update(folder, 'ticket', discordSentAt='x')
                self.assertTrue(run.private_release_ready(NOW), 'a held ticket the new rule has not seen wakes the job')
                release_queue.update(folder, 'checked', discordSentAt='x')
                self.assertEqual(release_queue.retry_ticket_news(folder, 'v2', lambda _: None), ['ticket'])
                release_queue.update(folder, 'ticket', held=True, holdReason='its Rams +5.5 leg: out')
                self.assertFalse(run.private_release_ready(NOW), 'the same rule does not loop on it')
                release_queue.update(folder, 'ticket', held=False, holdReason=None)
            rows = {row['id']: row for row in release_queue.load(folder)['plays']}
            self.assertEqual((rows['ticket']['held'], rows['ticket']['holdReason'], rows['ticket']['precheckedAt']), (False, None, None))
            self.assertTrue(all(rows[key]['held'] for key in ('checked', 'other-kind', 'caption')))
            self.assertEqual(release_queue.retry_ticket_news(folder, 'v2', lambda _: None), [])

    def test_expired_unreleased_admission_reopens_for_fresh_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            release_queue.save(root, {'plays': [
                {'id': 'stale', 'pick': {'expiresAt': '2026-10-11T11:59:00Z'}},
                {'id': 'live', 'pick': {'expiresAt': '2026-10-11T12:01:00Z'}},
                {'id': 'sent', 'discordSentAt': '2026-10-11T11:58:00Z',
                 'pick': {'expiresAt': '2026-10-11T11:59:00Z'}},
            ]})
            messages = []
            self.assertEqual(release_queue.reopen_expired(root, NOW, log=messages.append), ['stale'])
            self.assertEqual([row['id'] for row in release_queue.load(root)['plays']], ['live', 'sent'])
            self.assertEqual(messages, ['private admission reopened for a fresh price: stale'])

    def test_expired_hold_preserves_reason_and_blocks_reusing_the_same_capture(self):
        with tempfile.TemporaryDirectory() as folder:
            pick = {'id': 'stale', 'quotedAt': '2026-10-11T11:40:00Z', 'expiresAt': '2026-10-11T11:59:00Z'}
            release_queue.save(folder, {'plays': [
                {'id': pick['id'], 'held': True, 'holdReason': 'Target share changed.', 'pick': pick},
            ]})
            self.assertEqual(release_queue.reopen_expired(folder, NOW, log=lambda _: None), ['stale'])
            receipt = json.loads(release_queue.withdrawal_path(folder).read_text())
            self.assertEqual(receipt['reason'], 'Target share changed.')
            self.assertEqual(receipt['admission']['pick'], pick)
            grades = release_queue.withdrawn_straights(folder, NOW)
            self.assertIsNotNone(release_queue.withdrawn_quote_refusal(pick, grades))
            self.assertIsNone(release_queue.withdrawn_quote_refusal(
                dict(pick, quotedAt='2026-10-11T12:01:00Z'), grades))

    def test_delivery_clock_reads_the_private_kickoff_without_a_public_row(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            release_queue.save(root, {'plays': [{'id': 'one', 'league': 'NFL',
                                                 'kickoffs': ['2026-10-11T17:00:00Z'], 'pick': {}}]})
            original = run.CONF
            try:
                run.CONF = root
                self.assertFalse(run.private_release_ready(datetime(2026, 10, 11, 13, 14, tzinfo=timezone.utc)))
                self.assertTrue(run.private_release_ready(datetime(2026, 10, 11, 13, 15, tzinfo=timezone.utc)))
            finally:
                run.CONF = original


if __name__ == '__main__':
    unittest.main()
