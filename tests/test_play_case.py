"""The longer case behind a straight (owner, Dec 2: the reasons need to be "a little better or lengthier")."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import build_site
import discord_post
import play_case
import slip_links
import x_post

AT = datetime(2026, 12, 3, 17, 5, tzinfo=timezone.utc)
CASE = ['Nine shots a game since Castle came back, down from 14.', 'San Antonio has won its last four by 15 or more.',
        'Under 14.5 in 7 of his last 9.']
REVIEW = {'reviewer': 'kookn-desk', 'why': "Castle's back and Fox went from 14 shots a game to 9. His number's still 14.5.",
          'role': 'Fox starts next to Castle and has played 28 minutes a night since.', 'countercase': 'A close game means more shots.',
          'case': CASE, 'sources': [
              {'url': 'https://www.espn.com/nba/player/gamelog/_/id/4066259', 'fact': 'Shots the last 9 games: 9 a night. Under 14.5 in 7.'},
              {'url': 'https://www.espn.com/nba/team/schedule/_/name/sa', 'fact': 'The Spurs won their last four by 15, 22, 18 and 31.'}]}
PLAY = {'id': 'NBA-reviewed-1', 'league': 'NBA', 'player': "De'Aaron Fox", 'stat': 'pts', 'direction': 'under', 'line': 14.5,
        'book': 'DraftKings', 'period': 'full_game', 'kickoff': '2026-12-04T01:00:00Z', 'odds': -122, 'sourceReview': REVIEW}
URL = 'https://sportsbook.draftkings.com/event/35116440?outcomes=0QA394491521%232390660983_13L42648Q1-23932598Q20'


def refused(at=AT, **change):
    review = {**REVIEW, **change}
    return play_case.refusal(dict(PLAY, sourceReview=review), review, at)


class Case(unittest.TestCase):
    def test_a_straight_needs_two_or_three_facts_from_december_3(self):
        self.assertIsNone(refused())
        self.assertIn('two or three', refused(case=None))
        self.assertIsNone(refused(datetime(2026, 12, 2, 17, tzinfo=timezone.utc), case=None))
        for case in (CASE[:1], CASE + CASE[:1], 'Nine shots a game.', [CASE[0], '']):
            self.assertIn('2 or 3 facts', refused(case=case))
        self.assertIsNone(refused(case=None, automated=True))            # the backstop states only stored facts

    def test_every_fact_has_a_number_from_the_reviews_own_sources(self):
        self.assertIn('needs a number', refused(case=[CASE[0], 'San Antonio keeps blowing teams out.']))
        self.assertIn('not in any sourced fact', refused(case=[CASE[0], 'San Antonio has won its last 11 by 20 or more.']))

    def test_facts_stay_short_say_something_new_and_argue_for_our_side(self):
        self.assertIn('130 characters', refused(case=[CASE[0], 'San Antonio has won its last four by 15 or more, and that has meant he '
                                                      'sits most of the fourth quarter on the bench while the reserves play it out.']))
        # Owner, Dec 16: 130 characters (was 90), so a fact this long now passes.
        self.assertIsNone(refused(case=[CASE[0], 'San Antonio has won its last four by 15 or more, and that has meant he '
                                                 'sits most of the fourth quarter.']))
        self.assertIn('same thing twice', refused(case=[CASE[0], CASE[0].replace('Nine', '9')]))
        self.assertIn('over 14.5', refused(case=[CASE[0], 'He went over 14.5 in 7 of 9.']))

    def test_times_dates_ordinals_and_minutes_are_not_stats_and_median_is_allowed(self):
        import play_case
        self.assertEqual(play_case.stat_numbers('Tips at 7:30 pm on Dec 14 after his 3rd start; 25:30 a night, 12/14/2026.'), [])
        self.assertEqual(play_case.stat_numbers('He went 12/14 from the line.'), ['12', '14'])   # a split, not a date
        self.assertEqual(play_case.stat_numbers('Nine shots since Dec. 14th, 2026 and 11 rebounds'), ['11'])
        self.assertIsNone(refused(case=[CASE[0], 'San Antonio has won four by 15 or more since Dec 1, his 3rd week back at 7:30 tips.']))
        self.assertIn('not in any sourced fact', refused(case=[CASE[0], 'San Antonio won by 27 on Dec 1.']))
        self.assertIsNone(refused(case=[CASE[0], 'His median is 15 or more in four straight Spurs wins.']))

    def test_from_december_5_his_recent_games_are_not_enough(self):
        counts = dict(why='He has stayed under 14.5 in 7 of his last 9.', case=['Under 14.5 in 7 of the 9.', 'Nine shots a night in 28 minutes.'],
                      role='28 minutes a night.')
        after = datetime(2026, 12, 5, 12, tzinfo=timezone.utc)
        self.assertIsNone(refused(**counts))                                   # plays already posted keep their words
        self.assertIn('a real reason', refused(after, **counts))
        self.assertIsNone(refused(after))                                      # "since Castle came back" is one
        self.assertIsNone(refused(after, **counts, automated=True))

    def test_x_gets_the_case_and_the_link_in_one_reply(self):
        text = slip_links.reply(PLAY, URL)
        self.assertTrue(text.startswith('The case:\n• Nine shots'))
        self.assertIn(CASE[2], text)
        self.assertIn(URL, text)
        self.assertTrue(text.endswith('21+ only'))
        self.assertLessEqual(x_post.tweet_length(text), x_post.LIMIT)
        long = [('x' * 80 + f' {n} times') for n in (1, 2, 3)]
        text = slip_links.reply(dict(PLAY, sourceReview=dict(REVIEW, case=long)), URL)
        self.assertIn(long[1], text)
        self.assertNotIn(long[2], text)                                  # the weakest fact gives way, never the link
        self.assertIn(URL, text)

    def test_a_play_with_no_link_still_gets_its_case(self):
        fanduel = dict(PLAY, book='FanDuel')
        self.assertNotIn('http', slip_links.reply(fanduel))
        self.assertIn(CASE[1], slip_links.reply(fanduel))
        self.assertEqual(slip_links.line(fanduel), play_case.listed(CASE))

    def test_a_ticket_or_an_older_play_is_unchanged(self):
        old = dict(PLAY, sourceReview={k: v for k, v in REVIEW.items() if k != 'case'})
        self.assertTrue(slip_links.reply(old, URL).startswith('👉 One tap'))
        self.assertTrue(slip_links.line(old, URL).startswith('👉 [Open it'))
        self.assertEqual(play_case.facts(dict(PLAY, legs=[{}, {}])), [])
        self.assertEqual(play_case.after(REVIEW['why'], old), REVIEW['why'])

    def test_discord_shows_the_case_under_the_reason_and_the_age_line_stays_last(self):
        sent = []
        with patch.object(discord_post, 'http_send', lambda *a: None):
            discord_post.send_message('https://example.test/hook', f"Fox under 14.5\n{REVIEW['why']}",
                                      send=lambda _url, body, _headers: sent.append(body['content']) or (204, b''),
                                      slip=slip_links.line(PLAY, URL))
        self.assertLess(sent[0].index("His number's still 14.5."), sent[0].index(CASE[0]))
        self.assertLess(sent[0].index(CASE[2]), sent[0].index(URL))
        self.assertTrue(sent[0].endswith('21+ only'))

    def test_the_site_reads_the_reason_and_the_case_together(self):
        why = play_case.after(REVIEW['why'], dict(PLAY, sourceReview=dict(REVIEW, case=['Nine shots a game', CASE[1]])))
        self.assertTrue(why.endswith('still 14.5. Nine shots a game. San Antonio has won its last four by 15 or more.'))
        self.assertIs(build_site.play_case, play_case)


if __name__ == '__main__':
    unittest.main()
