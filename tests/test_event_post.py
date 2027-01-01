"""Event posts carry a card; a list people save may go out as words alone (owner, Dec 21)."""
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import event_post
import ticket_cards
import ticket_kit

STATE = {'course': 'Amuse-bouche', 'step': 1, 'stake': 50, 'banked': 0}


class MenuBoardTests(unittest.TestCase):
    def test_board_shows_the_next_course_and_only_fixed_targets(self):
        card = ticket_cards.menu_board_card(dict(STATE, kicker='Course 1 comes out Thursday'))
        self.assertEqual(ticket_kit.qa(card, 'board'), [])
        svg = card.svg()
        ET.fromstring(svg)
        for words in ('COURSE 1 COMES OUT THURSDAY', '$50 NEXT', '$500', '$1,000', 'ONE SHOT'):
            self.assertIn(words, svg)

    def test_board_after_dessert_aims_at_the_nightcap(self):
        card = ticket_cards.menu_board_card({'course': 'Coffee', 'step': 7, 'stake': 517.6, 'banked': 0,
                                             'kicker': 'Dessert is served'})
        self.assertEqual(ticket_kit.qa(card, 'board'), [])
        self.assertIn('THE NIGHTCAP IS $1,000', card.svg())


class LowAndSlowBoardTests(unittest.TestCase):
    def test_launch_board_shows_the_roast_and_only_its_own_dollars(self):
        import social_style
        state = {'course': 'Hour 1', 'step': 1, 'stake': 50, 'banked': 0}
        card = ticket_cards.low_slow_board_card(dict(state, kicker='First cook Saturday'))
        self.assertEqual(ticket_kit.qa(card, 'board'), [])
        svg = card.svg()
        ET.fromstring(svg)
        for words in ('LOW &amp; SLOW', 'FIRST COOK SATURDAY', '$50 → $1,000', 'BY CHRISTMAS DAY', 'THE COOK', 'ONE SHOT'):
            self.assertIn(words, svg)
        amounts = event_post.allowed_amounts(state)
        self.assertEqual(social_style.issues(svg, graphic=True, challenge=amounts), [])
        ok = "Low & Slow starts Saturday. $50 cooks into $1,000 by Christmas Day, one cook a day.\n\n21+ only"
        self.assertEqual([p for p in event_post.check_text(ok, amounts) if 'dollar' in p], [])

    def test_slow_state_reads_the_ledger_and_stops_once_burnt(self):
        import ladder
        from types import SimpleNamespace
        from datetime import datetime, timezone

        def rung(key, run, result, published):
            return ({'id': key, 'parlayType': 'ladder', 'publishedAt': published, 'status': 'active',
                     'ladder': {'run': run, 'step': 1, 'stake': 50, 'payout': 61.9, 'fullRollover': True}},
                    {'result': result})
        rows = [rung(f'r{run}', run, 'loss', f'2026-11-0{run}T12:00:00Z') for run in range(1, 7)]
        ctx = SimpleNamespace(first={p['id']: p for p, _ in rows}, latest={p['id']: dict(p, **l) for p, l in rows},
                              now=datetime(2026, 12, 11, 20, tzinfo=timezone.utc))
        self.assertEqual(event_post.slow_state(ctx), {'course': 'Hour 1', 'step': 1, 'stake': 50, 'banked': 0})
        with self.assertRaises(SystemExit):
            event_post.menu_state(ctx)        # the Tasting Menu board is not drawn for run 7
        burnt, late = rung('c1', 7, 'loss', '2026-12-12T15:00:00Z')
        ctx.first['c1'], ctx.latest['c1'] = burnt, dict(burnt, **late)
        with self.assertRaises(SystemExit) as stop:
            event_post.slow_state(ctx)
        self.assertIn('burnt', str(stop.exception))


class EventTextTests(unittest.TestCase):
    def test_menu_amounts_pass_and_any_other_dollar_figure_is_refused(self):
        amounts = event_post.allowed_amounts(STATE)
        ok = "Course 1 of the Christmas Tasting Menu is tonight. $50 rides toward $500.\n\n21+ only"
        self.assertEqual([p for p in event_post.check_text(ok, amounts) if 'dollar' in p], [])
        bad = "Course 1 is tonight. I put $200 on it.\n\n21+ only"
        self.assertTrue(any('dollar' in p for p in event_post.check_text(bad, amounts)))
        self.assertTrue(any('dollar' in p for p in event_post.check_text(ok)))

    def test_secret_santa_never_goes_public(self):
        self.assertIn('Secret Santa never goes public', event_post.check_text('Secret Santa is cooking.\n\n21+ only'))

    def test_a_missing_image_stops_before_anything_posts(self):
        with TemporaryDirectory() as folder:
            text = Path(folder) / 'post.txt'
            text.write_text('Soup Bowls start Friday.\n\n21+ only', encoding='utf-8')
            with patch.object(event_post, 'publish') as publish, self.assertRaises(SystemExit):
                event_post.main(['--key', 'soup:2026-12-18', '--text-file', str(text),
                                 '--image', str(Path(folder) / 'none.png'), '--channel', 'plays', '--go'])
            publish.assert_not_called()

    def test_check_only_without_go(self):
        with TemporaryDirectory() as folder:
            text = Path(folder) / 'post.txt'
            text.write_text('Soup Bowls start Friday.\n\n21+ only', encoding='utf-8')
            png = Path(folder) / 'card.png'
            png.write_bytes(b'\x89PNG\r\n\x1a\n' + b'0' * 32)
            with patch.object(event_post, 'publish') as publish, patch('builtins.print'):
                event_post.main(['--key', 'soup:2026-12-18', '--text-file', str(text), '--image', str(png),
                                 '--channel', 'recaps'])
            publish.assert_not_called()

    def test_an_unmarked_card_or_a_missing_channel_never_publishes(self):
        # Dec 19: the Open to Close card went to the wins channel, then the queue check cancelled its X post.
        with TemporaryDirectory() as folder:
            text = Path(folder) / 'post.txt'
            text.write_text('Soup Bowls start Friday.', encoding='utf-8')
            png = Path(folder) / 'card.png'
            png.write_bytes(b'\x89PNG\r\n\x1a\n' + b'0' * 32)
            base = ['--key', 'soup:2026-12-18', '--text-file', str(text), '--image', str(png), '--go']
            with patch.object(event_post, 'publish') as publish, patch('builtins.print'):
                self.assertEqual(event_post.main([*base, '--channel', 'plays']), 1)
                with self.assertRaises(SystemExit), patch('sys.stderr'):
                    event_post.main(base)
            publish.assert_not_called()

    def test_an_owner_slip_posts_only_when_the_picture_was_checked(self):
        # Jan 1: the owner asked for their own slip on the post and the tool took only our drawn cards.
        with TemporaryDirectory() as folder:
            text = Path(folder) / 'post.txt'
            text.write_text('Notre Dame parlay +365 DraftKings', encoding='utf-8')
            png = Path(folder) / 'slip.png'
            png.write_bytes(b'\x89PNG\r\n\x1a\n' + b'0' * 32)
            base = ['--text-file', str(text), '--owner-slip', str(png), '--go']
            good = ['--key', 'owner-slip:2027-01-01', '--channel', 'plays', '--slip-checked']
            with patch.object(event_post, 'publish', return_value={'dueAt': 'x', 'bufferPostId': 'b', 'discord': {
                    'messageId': '1'}}) as publish, patch('builtins.print'):
                self.assertEqual(event_post.main([*base, *good[:-1]]), 1)
                self.assertEqual(event_post.main([*base, *good[2:], '--key', 'soup:2027-01-01']), 1)
                self.assertEqual(event_post.main([*base, '--key', good[1], '--channel', 'recaps', '--slip-checked']), 1)
                publish.assert_not_called()
                self.assertEqual(event_post.main([*base, *good]), 0)
            self.assertIs(publish.call_args.kwargs['owner_slip'], True)

    def test_the_queue_check_keeps_a_checked_owner_slip_and_nothing_else(self):
        import buffer_post
        slip = {'id': 'owner-slip:2027-01-01', 'kind': 'buffer:hype', 'ownerSlip': {'sha256': 'a' * 64, 'checked': True}}
        self.assertTrue(buffer_post.owner_slip_post(slip))
        for bad in ({'id': 'soup:2027-01-01'}, {'kind': 'buffer:play'}, {'ownerSlip': None},
                    {'ownerSlip': {'sha256': 'a' * 64}}, {'ownerSlip': {'sha256': 'x', 'checked': True}}):
            self.assertFalse(buffer_post.owner_slip_post({**slip, **bad}), bad)

    def test_length_counts_the_age_line_x_adds(self):
        self.assertTrue(any('too long' in p for p in event_post.check_text('a ' * 139)))

    def test_unit_example_is_the_only_new_dollar_wording(self):
        self.assertEqual(event_post.check_text("Chef's Picks at $25 A UNIT: +$450"), [])
        for bad in ('I made $450', '$25 a unit', '$30 A UNIT: +$450', '$25 A UNIT: +$450 and I bet $200'):
            self.assertTrue(event_post.check_text(bad), bad)

    def test_publish_records_the_discord_attachment_receipt(self):
        import contextlib
        import buffer_post
        import discord_post
        import run
        import x_post
        saved = {}
        with TemporaryDirectory() as folder:
            png = Path(folder) / 'card.png'
            png.write_bytes(b'\x89PNG\r\n\x1a\n' + b'0' * 32)
            with patch.object(run, 'Lock', lambda *a, **k: contextlib.nullcontext()), \
                    patch.object(x_post, 'load_log', return_value={'posts': []}), \
                    patch.object(x_post, 'save_log', side_effect=lambda log: saved.update(log)), \
                    patch.object(run, 'commit_log', return_value={}), \
                    patch.object(discord_post, 'webhook', return_value='plays-hook'), \
                    patch.object(discord_post, 'send_message',
                                 return_value={'id': '42', 'image': 'https://cdn.discordapp.com/x.png'}) as send, \
                    patch.object(buffer_post, 'free_slot', side_effect=lambda due, taken: due), \
                    patch.object(buffer_post, 'taken', return_value=[]), \
                    patch.object(buffer_post, 'x_channel', return_value={'id': 'c'}), \
                    patch.object(buffer_post, 'create_post', return_value='b1'), patch('builtins.print'):
                entry = event_post.publish('soup:2026-12-18', 'Soup Bowls start Friday.', png, (), channel='plays')
        mirror = entry['discord']
        self.assertEqual((send.call_args.args[0], mirror['channel']), ('plays-hook', 'plays'))
        self.assertEqual((mirror['messageId'], mirror['attachmentReceipt'], mirror['attachmentState']),
                         ('42', 'https://cdn.discordapp.com/x.png', 'attached'))
        self.assertEqual(saved['posts'][0]['id'], 'soup:2026-12-18')


class TextOnlyTests(unittest.TestCase):
    def test_a_list_goes_out_with_no_card_and_logs_none(self):
        import buffer_post
        import discord_post
        import run
        import x_post
        log = {'posts': []}
        with TemporaryDirectory() as folder, patch.object(run, 'CONF', Path(folder)), patch.object(run, 'commit_log', return_value=''), \
                patch.object(x_post, 'load_log', return_value=log), patch.object(x_post, 'save_log'), \
                patch.object(event_post, 'discord_hook', return_value='https://hook'), \
                patch.object(discord_post, 'send_message', return_value={'id': '9'}) as sent, \
                patch.object(buffer_post, 'x_channel', return_value={'id': 'c'}), \
                patch.object(buffer_post, 'create_post', return_value='b1') as queued:
            entry = event_post.publish('hit-rates:2026-12-21', 'words', None, (), channel='recaps')
        self.assertNotIn('image_url', sent.call_args.kwargs)
        self.assertIsNone(queued.call_args.kwargs['image_url'])
        self.assertEqual((entry['card'], entry['discord'].get('attachmentState'), 'image' in entry), (False, None, False))
        self.assertEqual(log['posts'], [entry])


if __name__ == '__main__':
    unittest.main()
