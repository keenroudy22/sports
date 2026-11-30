import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import buffer_post

T = datetime(2026, 11, 29, 22, 25, tzinfo=timezone.utc)


class PlaySlot(unittest.TestCase):
    def test_normal_spacing_when_it_fits(self):
        busy = [T + timedelta(minutes=4)]
        slot = buffer_post.play_slot(T + timedelta(minutes=5), busy, T + timedelta(hours=1))
        self.assertEqual(slot, busy[0] + buffer_post.PLAY_SPACING)   # plays go ten minutes apart (Nov 30)

    def test_second_play_in_a_window_uses_ten_minutes_rather_than_missing_x(self):
        # Nov 29: Graves went at 5:29, Paul Reed's 6:00 tip left a 5:45 cutoff.
        graves = datetime(2026, 11, 29, 22, 29, tzinfo=timezone.utc)
        cutoff = datetime(2026, 11, 29, 22, 45, tzinfo=timezone.utc)
        slot = buffer_post.play_slot(datetime(2026, 11, 29, 22, 32, tzinfo=timezone.utc), [graves], cutoff)
        self.assertEqual(slot, graves + buffer_post.PLAY_TIGHT_SPACING)
        self.assertLess(slot, cutoff)

    def test_never_closer_than_ten_minutes(self):
        busy = [T, T + timedelta(minutes=10)]
        slot = buffer_post.play_slot(T + timedelta(minutes=1), busy, T + timedelta(minutes=15))
        self.assertGreaterEqual(slot, T + timedelta(minutes=20))

    def test_every_play_planner_uses_the_fallback(self):
        root = Path(__file__).resolve().parents[1] / 'scripts'
        self.assertIn('buffer_post.play_slot(', (root / 'nba_trial_runtime.py').read_text(encoding='utf-8'))
        self.assertIn('buffer_post.play_slot(', (root / 'cbb_picks.py').read_text(encoding='utf-8'))
        plan = (root / 'buffer_post.py').read_text(encoding='utf-8')
        self.assertIn("kind == 'play' and spacing > PLAY_TIGHT_SPACING", plan)


if __name__ == '__main__':
    unittest.main()
