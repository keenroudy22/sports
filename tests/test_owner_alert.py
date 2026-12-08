import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
import owner_alert


class OwnerAlertTests(unittest.TestCase):
    def test_sends_title_and_message(self):
        with patch.object(owner_alert.run, 'alert', return_value=True) as alert:
            self.assertEqual(owner_alert.main(['Giddey out', 'Bulls ML and Buzelis under hurt; both stand.']), 0)
        alert.assert_called_once()
        self.assertEqual(alert.call_args.args, ('Giddey out', 'Bulls ML and Buzelis under hurt; both stand.'))

    def test_needs_two_non_empty_arguments(self):
        with patch.object(owner_alert.run, 'alert') as alert:
            self.assertEqual(owner_alert.main(['only one']), 2)
            self.assertEqual(owner_alert.main(['', 'x']), 2)
        alert.assert_not_called()


if __name__ == '__main__':
    unittest.main()
