import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import social_style  # noqa: E402
import ticket_cards  # noqa: E402


class LottoExampleStake(unittest.TestCase):
    """Owner, Dec 16: a lotto card shows "$20 WINS $X"; other tickets keep "$50 WINS $X"."""

    def test_lotto_uses_twenty(self):
        self.assertEqual(ticket_cards.example_stake({'parlayStyle': 'stored-lotto'}), 20)
        self.assertEqual(ticket_cards.example_stake({'lotto': True}), 20)

    def test_other_tickets_keep_fifty(self):
        self.assertEqual(ticket_cards.example_stake({'parlayStyle': 'stored-fun'}), 50)
        self.assertEqual(ticket_cards.example_stake({}), 50)

    def test_explicit_stake_wins(self):
        self.assertEqual(ticket_cards.example_stake({'parlayStyle': 'stored-lotto', 'example_stake': 25}), 25)

    def test_twenty_example_is_not_a_personal_amount(self):
        self.assertEqual(social_style.privacy_issues('$20 WINS $234'), [])
        self.assertTrue(social_style.privacy_issues('I put $20 on it'))


if __name__ == '__main__':
    unittest.main()
