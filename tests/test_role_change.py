import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import nba_reviewed_props as n

NOW = datetime(2026, 11, 30, 17, 0, tzinfo=timezone.utc)


class RoleChange(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / 'player-quotes').mkdir()
        (self.root / 'player-quotes' / 'nba-2027-2026-11-29.jsonl').write_text('{"athleteId": "3032976"}\n')

    def play(self, direction='under', role="His minutes were 22, 20 and 31 off the bench."):
        return {'direction': direction, 'team': '15', 'athleteId': '5105623',
                'sourceReview': {'role': role}}

    def test_the_kelel_ware_under_is_refused_after_a_minutes_jump(self):
        row = {'currentRole': {'minutes': [22, 20, 31]}}
        held = n.role_change_refusal(self.play(), row, [], self.root, NOW)
        self.assertIn('minutes jump', held)
        self.assertIsNone(n.role_change_refusal(self.play('over'), row, [], self.root, NOW))
        steady = {'currentRole': {'minutes': [22, 24, 23]}}
        self.assertIsNone(n.role_change_refusal(self.play(), steady, [], self.root, NOW))

    def test_a_rotation_teammate_out_must_be_named_in_the_role(self):
        row = {'currentRole': {'minutes': [22, 24, 23]}}
        out = [{'athleteId': '3032976', 'name': 'Myles Turner', 'status': 'Out', 'team': '15'},
               {'athleteId': '1', 'name': 'Deep Bench', 'status': 'Out', 'team': '15'},
               {'athleteId': '2', 'name': 'Other Team', 'status': 'Out', 'team': '24'}]
        held = n.role_change_refusal(self.play('over'), row, out, self.root, NOW)
        self.assertIn('Myles Turner is out', held)
        named = self.play('over', role='With Myles Turner out he started and played 31 minutes last game.')
        self.assertIsNone(n.role_change_refusal(named, row, out, self.root, NOW))

    def test_the_route_runs_the_check_on_admission(self):
        source = (Path(__file__).resolve().parents[1] / 'scripts' / 'nba_reviewed_props.py').read_text()
        self.assertIn('role_change_refusal(play, r, rows, root, now)', source)


if __name__ == '__main__':
    unittest.main()


class Agreement(unittest.TestCase):
    def test_never_against_our_own_number(self):
        play = {'direction': 'under', 'line': 4.5, 'stat': 'reb'}
        review = {'why': 'Durant is down from 36 minutes to 29 and Houston crashes the glass.'}
        self.assertIn('own number', n.agreement_refusal(play, {'projection': {'value': 5.4}}, review))
        self.assertIsNone(n.agreement_refusal(play, {'projection': {'value': 4.8}}, review))
        self.assertIsNone(n.agreement_refusal(dict(play, direction='over'), {'projection': {'value': 5.4}}, review))
        self.assertIsNone(n.agreement_refusal(dict(play, stat='pts', line=11.5), {'projection': {'value': 12.0}}, review))

    def test_a_hit_rate_alone_is_not_a_reason(self):
        canned = {'why': "I'm taking Kevin Durant under: 7 of his last 10 totals stayed below this number."}
        self.assertIn('real reason', n.agreement_refusal({'direction': 'under', 'line': 4.5, 'stat': 'reb'}, {}, canned))


class ReplacementDay(unittest.TestCase):
    def test_only_the_owner_replacement_day_gets_room(self):
        from datetime import date
        import staking
        self.assertEqual(staking.limit(date(2026, 11, 30), {}, NOW), 10)
        self.assertEqual(staking.limit(date(2026, 12, 1), {}, NOW), 7)

    def test_failed_plays_may_be_replaced_in_their_own_game(self):
        import nba_pick_policy
        self.assertEqual(len(nba_pick_policy.REPLACED['2026-11-30']), 3)
        source = (Path(__file__).resolve().parents[1] / 'scripts' / 'nba_trial.py').read_text()
        self.assertIn("row.get('id') not in replaced", source)


class OwnerWithdrawn(unittest.TestCase):
    def test_withdrawn_plays_leave_every_reader(self):
        import json as _json
        import nba_pick_policy
        import nba_trial_runtime
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            gone = sorted(nba_pick_policy.OWNER_WITHDRAWN)[0]
            rows = [{'type': 'publish', 'id': gone}, {'type': 'settle', 'id': gone},
                    {'type': 'publish', 'id': 'NBA-reviewed-401910066-5082206-pts-over-dk'}]
            (root / 'nba-2027.jsonl').write_text(''.join(_json.dumps(r) + '\n' for r in rows))
            kept = nba_trial_runtime.rows(root)
            self.assertEqual([r['id'] for r in kept], ['NBA-reviewed-401910066-5082206-pts-over-dk'])
        self.assertEqual(len(nba_pick_policy.OWNER_WITHDRAWN), 5)


class NoWhyOnCards(unittest.TestCase):
    def test_new_cards_drop_the_reason_and_old_cards_keep_it(self):
        from unittest import mock
        import ticket_cards
        seen = []
        real = ticket_cards.reason_lines
        with mock.patch.object(ticket_cards, 'reason_lines', side_effect=lambda r, w: seen.append(r) or real(r, w)):
            base = {'kind': 'player', 'featured': False, 'seriesLabel': 'BEST BET', 'player': 'Ann Able', 'team': 'MIL',
                    'away': 'SA', 'home': 'MIL', 'team_colors': {'SA': ('#000', '#fff'), 'MIL': ('#000', '#fff')},
                    'when': 'Nov 30 · 8:00 PM', 'side': 'OVER', 'line': '12.5', 'market': 'pts', 'odds': 100,
                    'book': 'DraftKings', 'units': 1, 'reason': 'He has gone over in seven of his last ten.',
                    'photo': None, 'team_logo': None, 'away_logo': None, 'home_logo': None, 'chance': None, 'needs': None}
            for published in ('2026-11-30T17:00:00Z', '2026-12-01T15:00:00Z'):
                try:
                    ticket_cards.play_card(dict(base, published=published))
                except Exception:
                    pass
        self.assertEqual(seen, ['He has gone over in seven of his last ten.'])

    def test_the_morning_lotto_left_the_ticket_record(self):
        import nba_pick_policy
        self.assertIn('NBA-2026-11-30-fun-27551e4debec', nba_pick_policy.OWNER_WITHDRAWN)


class FootballWithdrawn(unittest.TestCase):
    def test_a_withdrawn_climb_step_leaves_the_record_reader(self):
        import build_site
        reports = [{'league': 'NFL', 'publishedAt': '2026-11-30T19:35:00Z',
                    'parlays': [{'id': 'NFL-2026-W12-ladder-1130-c6s1-dk', 'parlayType': 'ladder'},
                                {'id': 'NFL-keep', 'parlayType': 'longshot'}]}]
        first, latest = build_site.first_publications(reports)
        self.assertEqual(sorted(first), ['NFL-keep'])
        self.assertEqual(sorted(latest), ['NFL-keep'])
