import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import daily_potd
import staking

NOW = datetime(2026, 11, 30, 14, 0, tzinfo=timezone.utc)


class ChefTwoUnits(unittest.TestCase):
    """Owner, Nov 29: the day's named Chef's Pick is 2u."""

    def test_named_chef_straight_expects_two_units(self):
        play = {'id': 'x', 'lane': 'best_bet', 'dailyChef': True}
        self.assertEqual(staking.expected(play), 2)
        self.assertEqual(staking.apply(dict(play), NOW)['riskUnits'], 2)
        self.assertEqual(staking.expected({'id': 'x', 'lane': 'best_bet'}), 1)
        self.assertEqual(staking.expected(dict(play, legs=[{}])), 1)

    def test_reserve_names_one_chef_a_day(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / 'data').mkdir()
            play = {'id': 'NBA-reviewed-1', 'book': 'DraftKings', 'odds': -115, 'riskUnits': 2,
                    'kickoff': '2026-12-01T00:00:00Z'}
            self.assertEqual(daily_potd.reserve_play(play, root, NOW), '2026-11-30')
            self.assertEqual(daily_potd.designation(play, root), '2026-11-30')
            self.assertEqual(daily_potd.reserve_play(play, root, NOW), '2026-11-30')
            with self.assertRaisesRegex(ValueError, "already has its Chef's Pick"):
                daily_potd.reserve_play(dict(play, id='other'), root, NOW)
            # A 1u copy of the same play does not carry the label.
            self.assertIsNone(daily_potd.designation(dict(play, riskUnits=1), root))

    def test_queued_play_is_upgraded_with_its_exposure_checked(self):
        import daily_chef_review
        row = {'league': 'NFL', 'pick': {'id': 'NFL-p', 'lane': 'best_bet', 'riskUnits': 1,
                                          'stakingPolicy': staking.CURRENT_VERSION}}
        ctx = SimpleNamespace(now=NOW)
        with mock.patch.object(staking, 'check', return_value=None):
            pick = daily_chef_review.upgrade_to_chef(row, ctx)
        self.assertEqual((pick['riskUnits'], pick['dailyChef']), (2, True))
        with mock.patch.object(staking, 'check', return_value='shared exposure: 5u daily limit'):
            with self.assertRaisesRegex(ValueError, 'daily limit'):
                daily_chef_review.upgrade_to_chef(row, ctx)

    def test_admission_routes_carry_the_flag(self):
        root = Path(__file__).resolve().parents[1] / 'scripts'
        self.assertIn("spec.get('chef') is True", (root / 'football_reviewed_props.py').read_text())
        self.assertIn("chef=spec.get('chef') is True", (root / 'nba_reviewed_props.py').read_text())
        self.assertIn("'dailyChef'", (root / 'nba_trial.py').read_text())


if __name__ == '__main__':
    unittest.main()
