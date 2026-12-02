import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import buffer_post
import post_windows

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

    def test_gaps_between_plays_are_uneven_but_stable(self):
        # Dec 2: five straights went out exactly twenty minutes apart, to the second.
        ids = [f'NBA-reviewed-40191008{n}-{n}-pts-under-dk' for n in range(12)]
        gaps = [post_windows.play_gap(key) for key in ids]
        self.assertEqual(gaps, [post_windows.play_gap(key) for key in ids], 'a retry keeps its slot')
        self.assertTrue(all(timedelta(minutes=10) <= gap < timedelta(minutes=18) for gap in gaps))
        self.assertGreater(len(set(gaps)), 8)
        busy = [T]
        for key in ids[:5]:
            busy.append(buffer_post.play_slot(T + timedelta(minutes=1), busy, T + timedelta(hours=4), key=key))
        steps = [later - earlier for earlier, later in zip(busy, busy[1:])]
        self.assertEqual(len(set(steps)), 5)
        self.assertTrue(all(step >= timedelta(minutes=10) for step in steps))

    def test_an_uneven_gap_never_costs_a_play_its_x_slot(self):
        key = next(f'p{n}' for n in range(100) if post_windows.play_gap(f'p{n}') > timedelta(minutes=15))
        cutoff = T + timedelta(minutes=12)
        self.assertEqual(buffer_post.play_slot(T + timedelta(minutes=2), [T], cutoff, key=key),
                         T + timedelta(minutes=10))

    def test_every_play_planner_uses_the_fallback(self):
        root = Path(__file__).resolve().parents[1] / 'scripts'
        self.assertIn('buffer_post.play_slot(', (root / 'nba_trial_runtime.py').read_text(encoding='utf-8'))
        self.assertIn('buffer_post.play_slot(', (root / 'cbb_picks.py').read_text(encoding='utf-8'))
        plan = (root / 'buffer_post.py').read_text(encoding='utf-8')
        self.assertIn("kind == 'play' and spacing > PLAY_TIGHT_SPACING", plan)


if __name__ == '__main__':
    unittest.main()
