"""The green COOKED card and post for a ticket whose every leg hit (owner, Dec 3)."""
import copy
import sys
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import discord_post
import gates
import receipts
import run
import social_style
import ticket_card


def leg(player, athlete, title, odds, **extra):
    return {'player': player, 'athleteId': athlete, 'title': title, 'odds': odds, 'market': 'pts', 'line': 7.5,
            'direction': 'over', 'gameId': 'NBA-1', 'period': 'full_game', 'kickoff': '2026-12-03T00:00:00Z', **extra}


def ticket(**extra):
    row = {'id': 'NBA-2026-12-02-fun-test', 'league': 'NBA', 'family': 'NBA-alts', 'parlayType': 'longshot', 'kind': 'parlays',
           'parlayStyle': 'stored-fun', 'selectionMethod': 'stored-price-ticket-v1', 'book': 'DraftKings', 'odds': 300,
           'riskUnits': .25, 'gameIds': ['NBA-1'], 'publishedAt': '2026-12-02T14:33:12Z',
           'legs': [leg('Cam Spencer', '1', 'Cam Spencer 8+ points', -264), leg('Tyrese Maxey', '2', 'Tyrese Maxey 25+ points', -210),
                    leg('Derrick White', '3', 'Derrick White 4+ assists', -215), leg('Franz Wagner', '4', 'Franz Wagner 20+ points', -292)],
           'result': 'win', 'units': .75, 'settledAt': '2026-12-03T04:25:51Z', 'settlementBasis': 'official-stats-and-rules',
           'settlementLegResults': ['win'] * 4, 'settlementLegActuals': [10, 26, 4, 26],
           'actual': 'Cam Spencer: 10 points (win); Tyrese Maxey: 26 points (win)'}
    row.update(extra)
    return row


def words(svg):
    return [node.text or '' for node in ElementTree.fromstring(svg).iter() if node.tag.endswith('}text')]


class CookedTicketTests(unittest.TestCase):
    def draw(self, pick):
        return ticket_card.fun_final_svg(pick, {}, {}, fetch=lambda _: None)

    def test_a_stored_ticket_that_swept_gets_the_green_cooked_card(self):
        pick = ticket()
        self.assertTrue(receipts.has_fun_final(pick))
        self.assertEqual(receipts.result_card_key(pick), 'cooked-NBA-2026-12-02-fun-test-ticket')
        text = words(self.draw(pick))
        for word in ('COOKED', '+300 PARLAY', '4 FOR 4', '$50 WON $150', 'HAD 10', 'HAD 4', 'Franz Wagner', '20+ PTS'):
            self.assertIn(word, text)
        self.assertEqual(text.count('HAD 26'), 2)
        self.assertEqual(social_style.privacy_issues('\n'.join(text)), [])
        self.assertFalse([word for word in text if 'NET' in word or word.endswith('u')])

    def test_every_ticket_length_renders_every_leg(self):
        base = ticket()
        for count in (2, 3, 4, 5, 6, 8, 12):
            legs = [copy.deepcopy(base['legs'][i % 4]) for i in range(count)]
            pick = ticket(legs=legs, settlementLegResults=['win'] * count, settlementLegActuals=[10] * count, odds=1240)
            text = words(self.draw(pick))
            self.assertIn(f'{count} FOR {count}', text)
            self.assertEqual(text.count('HAD 10'), count)
            self.assertIn('+1240 LOTTO' if count in (4, 5, 6) else '+1240 LOTTO CASHED', text)
            self.assertEqual(receipts.leg_made(pick, 0), 'had 10')

    def test_four_on_the_floor_keeps_the_price_and_what_fifty_won(self):
        import ticket_cards, ticket_kit
        legs = [{'title': t, 'odds': -200, 'art': None, 'made': 'W 75-68', 'context': ('at Bradley', '8:00 PM ET')} for t in
                ('Nevada -1.5', 'Campbell +5.5', 'Belmont +3.5', 'Pepperdine +1.5')]
        card = ticket_cards.cooked_ticket_card(dict(odds=364, book='Fanatics', date='FRI DEC 18', legs=legs, price_estimated=True,
                                                    parlayStyle='cbb-four', personal_no_stake=True, settled='2026-12-19T05:48:12Z'))
        self.assertEqual(ticket_kit.qa(card, 'four'), [])
        self.assertIn('+364 FOUR ON THE FLOOR', words(card.svg()))
        self.assertIn('$50 WON $182', words(card.svg()))
        self.assertIn('at Bradley', words(card.svg()))
        self.assertNotIn('8:00 PM', words(card.svg()))
        self.assertEqual(receipts.example_won({'odds': 364, 'priceEstimated': True, 'parlayStyle': 'cbb-four'}), '$50 WON $182')
        self.assertEqual(receipts.example_won({'odds': 1099, 'parlayStyle': 'stored-lotto'}), '$20 WON $220')

    def test_a_side_says_how_much_it_won_by(self):
        pick = ticket(legs=[{'title': 'Lakers to win', 'odds': -150, 'marketType': 'moneyline', 'team': '13', 'line': None},
                            ticket()['legs'][0]], settlementLegResults=['win'] * 2, settlementLegActuals=[6, 10], parlayStyle='daily-double',
                      odds=113)
        self.assertIn('WON BY 6', words(self.draw(pick)))
        self.assertEqual(receipts.cooked_head(pick), 'COOKED 🔥🍳 +113 DAILY DOUBLE CASHED, 2 for 2 (DraftKings)\n$50 WON $57 💸')

    def test_anything_but_a_clean_sweep_keeps_the_plain_list(self):
        voided = ticket(settlementLegResults=['win', 'win', 'void', 'win'], settlementLegActuals=[10, 26, None, 26])
        lost = ticket(result='loss', settlementLegResults=['win', 'loss', 'win', 'win'], units=-.25)
        for pick, headline in ((voided, 'TICKET WON'), (lost, 'TICKET LOST')):
            text = words(self.draw(pick))
            self.assertIn(headline, text)
            self.assertNotIn('COOKED', text)
            self.assertEqual(receipts.cooked_head(pick), '')

    def test_the_x_post_leads_with_cooked_and_names_what_each_player_had(self):
        now = gates.when('2026-12-03T04:27:00Z')
        pick = ticket()
        log = {'posts': [{'id': pick['id'], 'kind': 'buffer:play', 'tweetId': '2128141012358807728',
                          'sentAt': '2026-12-02T14:55:31Z', 'discord': {'state': 'sent', 'messageId': '1'}}]}
        with patch.object(receipts, 'unit_fun_rows', return_value=[pick]):
            [plan] = receipts.cashed({}, {}, {}, log, now)
            [card] = receipts.result_cards({}, {}, {}, now, log)
        self.assertEqual(plan['card'], card['card'])
        self.assertEqual(plan['text'].splitlines()[:4], ['COOKED 🔥🍳 +300 PARLAY CASHED, 4 for 4 (DraftKings)',
                                                         '$50 WON $150 💸',
                                                         '✅ Cam Spencer 8+ points (had 10)', '✅ Tyrese Maxey 25+ points (had 26)'])
        self.assertIn('Who cashed with me? 💰', plan['text'])
        self.assertEqual(receipts.guard(plan), [])

    def test_a_ticket_graded_all_legs_won_gets_the_hype(self):
        # Owner, Dec 5: the +327 FanDuel sweep went out as a flat "cashed" line. "Hype that parlay up WAY MORE."
        pick = ticket(selectionMethod=None, settlementBasis=None, settlementLegResults=None, actual='all 4 legs won')
        self.assertEqual(receipts.leg_results(pick), ['win'] * 4)
        self.assertTrue(receipts.cooked_head(pick).startswith('COOKED 🔥🍳 +300 PARLAY CASHED, 4 for 4'))
        self.assertEqual(receipts.leg_results(dict(pick, actual='all 3 legs won')), [])
        self.assertEqual(receipts.leg_results(dict(pick, result='loss')), [])
        # ...and the green COOKED card, not a text-only line (owner, Dec 5: "Maybe graphics even").
        self.assertTrue(receipts.has_fun_final(pick))
        self.assertTrue(receipts.result_card_key(pick).endswith('-ticket'))
        self.assertIn('COOKED', words(self.draw(dict(pick, settlementLegActuals=[10, 26, 4, 26]))))
        self.assertFalse(receipts.has_fun_final(dict(pick, actual='all 3 legs won')))

    def test_a_discord_final_stuck_on_an_undrawn_card_moves_to_the_one_this_build_draws(self):
        now = gates.when('2026-12-03T14:30:00Z')
        pick = ticket()
        stuck = {'state': 'pending', 'text': 'FINAL', 'settledAt': pick['settledAt'], 'finalId': f"cashed:{pick['id']}",
                 'cardKey': f"cooked-{pick['id']}", 'error': 'card download failed: HTTPError', 'attempts': 112}
        log = {'posts': [{'id': pick['id'], 'kind': 'buffer:play', 'discord': {'state': 'sent', 'messageId': '1', 'result': stuck}}]}
        with patch.object(receipts, 'unit_fun_rows', return_value=[pick]):
            discord_post.queue_nba_fun_results(log, now)
            after = log['posts'][0]['discord']['result']
            self.assertEqual(after['cardKey'], f"cooked-{pick['id']}-ticket")
            self.assertTrue(after['text'].startswith('COOKED 🔥🍳 +300 PARLAY CASHED, 4 for 4 (DraftKings)\n$50 WON $150 💸\n✅ Cam Spencer'))
            self.assertTrue(after['text'].endswith('21+ only'))
            self.assertNotIn('error', after)
            # a sent Final never changes
            after.update(state='sent', cardKey='older-card', text='older words')
            discord_post.queue_nba_fun_results(log, now + timedelta(minutes=5))
            self.assertEqual(log['posts'][0]['discord']['result']['text'], 'older words')

    def test_a_ticket_already_on_discord_keeps_its_x_window_after_the_two_hour_quote(self):
        pick = {'selectionMethod': 'stored-price-ticket-v1', 'quotedAt': '2026-12-02T11:46:56Z', 'expiresAt': '2026-12-02T14:05:12Z'}
        expires = gates.when(pick['expiresAt'])
        self.assertEqual(run.release_window_end({}, pick), expires)                       # still private: the quote rules
        public = {'discordSentAt': '2026-12-02T13:57:00Z'}
        self.assertEqual(run.release_window_end(public, pick), gates.when('2026-12-02T17:46:56Z'))
        # Owner, Dec 19: "we need everything on x that hits the site": a reviewed football prop keeps the window too.
        self.assertGreater(run.release_window_end(public, dict(pick, selectionMethod='sourced-football-prop-v1')), expires)


if __name__ == '__main__':
    unittest.main()
