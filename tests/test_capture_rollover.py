import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import boxscores  # noqa: E402
import learning  # noqa: E402
import nba_capture  # noqa: E402


class Rollover(unittest.TestCase):
    def setUp(self):
        self.limit = boxscores.FILE_LIMIT
        boxscores.FILE_LIMIT = 200

    def tearDown(self):
        boxscores.FILE_LIMIT = self.limit

    def test_full_file_rolls_to_next_part_and_reads_back(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            rows = [{'id': f'a{i}', 'season': 2027, 'pad': 'x' * 60} for i in range(4)]
            nba_capture.append_changed(rows[:3], root, lambda r: r['id'])
            self.assertGreaterEqual((root / 'nba-2027.jsonl').stat().st_size, 200)
            nba_capture.append_changed(rows[3:], root, lambda r: r['id'])
            self.assertEqual(len(boxscores.read_store(root / 'nba-2027.jsonl')), 3)
            self.assertEqual([r['id'] for r in boxscores.read_store(root / 'nba-2027.p02.jsonl')], ['a3'])
            self.assertEqual(boxscores.verify(root), [])
            # A row already stored in the first file is not written again.
            self.assertEqual(nba_capture.append_changed(rows, root, lambda r: r['id']), 0)

    def test_parts_sort_after_the_first_file(self):
        names = sorted(['nba-2027.p02.jsonl', 'nba-2027.jsonl', 'nba-2027.p10.jsonl'])
        self.assertEqual(names[0], 'nba-2027.jsonl')

    def test_small_file_keeps_its_name(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(boxscores.room(folder, 'nba-2027').name, 'nba-2027.jsonl')

    def test_learning_store_rolls_and_reads_every_part_in_order(self):
        with tempfile.TemporaryDirectory() as folder:
            rows = [{'n': i, 'pad': 'y' * 70} for i in range(5)]
            for row in rows:
                learning.append('climb-offers', 2026, [row], folder)
            self.assertTrue((Path(folder) / 'climb-offers-2026.p02.jsonl').exists())
            self.assertEqual([r['n'] for r in learning.read('climb-offers', 2026, folder)], [0, 1, 2, 3, 4])
            self.assertEqual(boxscores.verify(Path(folder)), [])


if __name__ == '__main__':
    unittest.main()
