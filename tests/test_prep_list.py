"""Prep List (owner, Dec 1 and 2): one NBA player whose job changed, the real reason, the line and a read."""
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import prep_list
import social_style
import x_post

NOW = datetime(2026, 12, 2, 17, 0, tzinfo=timezone.utc)          # noon Eastern, Wednesday
KICK = '2026-12-03T00:30:00Z'                                     # 7:30 PM Eastern
DAY = NOW.date()
LAST = datetime(2026, 12, 1, 1, 0, tzinfo=timezone.utc)           # the team's last game, Nov 30 Eastern
GAMES = {'NBA-9': {'id': 'NBA-9', 'providerId': '9', 'kickoff': KICK,
                   'teams': {'home': {'id': '29', 'shortName': 'Grizzlies'}, 'away': {'id': '16', 'shortName': 'Timberwolves'}}}}
INJURIES = {'gameAvailability': {'9': {'rows': [
    {'athleteId': '100', 'name': 'Cameron Boozer', 'team': '29', 'status': 'Out'}]}}}


def season(before=(10,) * 8, since=(32, 29, 33), points=(3,) * 8, lately=(12, 9, 11), mate=None, starter=True):
    """Two-day-apart games ending LAST; mate maps a game number to another Grizzly's minutes (None: did not play)."""
    minutes, scored = list(before) + list(since), list(points) + list(lately)
    out = []
    for i, (m, p) in enumerate(zip(minutes, scored)):
        players = [{'id': '1', 'name': 'Kris Murray', 'team': '29', 'group': 'F', 'dnp': False,
                    'starter': starter and i >= len(before), 'stats': {'min': m, 'pts': p, 'reb': 3, 'ast': 1}}]
        for other, (name, group, log) in (mate or {'100': ('Cameron Boozer', 'F', lambda i: 28 if i < len(before) else None)}).items():
            if log(i):
                players.append({'id': other, 'name': name, 'team': '29', 'group': group, 'dnp': False, 'starter': True,
                                'stats': {'min': log(i), 'pts': 15, 'reb': 8, 'ast': 2}})
        at = LAST - timedelta(days=2 * (len(minutes) - 1 - i))
        out.append({'kickoff': at.strftime('%Y-%m-%dT%H:%MZ'), 'teams': {'29': {}, '5': {}}, 'players': players})
    return out


def row(line=7.5, stat='pts', hold=None, over=-110, book='DraftKings'):
    return {'eventId': '9', 'team': '29', 'athleteId': '1', 'name': 'Kris Murray', 'stat': stat, 'line': line,
            'book': book, 'kickoff': KICK, 'hold': hold, 'teamAbbr': 'MEM', 'over': over}


def quote(kickoff, line, stat='pts', book='DraftKings', hours=3):
    seen = datetime.fromisoformat(kickoff.replace('Z', '+00:00')) - timedelta(hours=hours)
    return {'athleteId': '1', 'stat': stat, 'book': book, 'kickoff': kickoff, 'line': line,
            'retrievedAt': seen.strftime('%Y-%m-%dT%H:%M:%SZ')}


def find(rows=None, boxes=None, injuries=INJURIES, quotes=(), taken=()):
    return prep_list.candidates(rows or [row()], injuries, boxes or season(), GAMES, list(quotes), set(taken), NOW, DAY)


class PrepList(unittest.TestCase):
    def test_the_post_says_what_changed_why_where_the_line_was_and_the_lean(self):
        quotes = [quote('2026-11-25T01:00:00Z', 4.5), quote('2026-11-27T01:00:00Z', 5.5)]
        entry, = find([row(8.5)], season(), quotes=quotes)
        self.assertEqual((entry['because'], entry['read'], entry['then']), (['Cameron Boozer'], 'over', (date(2026, 11, 24), 4.5)))
        body = prep_list.text(entry, DAY)
        self.assertEqual(body, 'Kris Murray went from 10 minutes a night to 31 🍳\n\n'
                               'Cameron Boozer is out. The Grizzlies have started him three straight. Points in those: 12, 9, 11.\n\n'
                               "His line was 4.5 on Nov 24. Tonight it's 8.5, -110 at DraftKings.\n\n"
                               "It's still short. I lean over.\n\n21+ only")
        self.assertLessEqual(x_post.tweet_length(body), x_post.LIMIT)
        self.assertEqual(x_post.x_style(body) + social_style.issues(body), [])
        self.assertNotIn('not a bet', body.lower())

    def test_when_the_book_caught_up_it_names_the_number_worth_waiting_for(self):
        entry, = find([row(10.5)], quotes=[quote('2026-11-27T01:00:00Z', 5.5)])
        self.assertEqual(entry['read'], 'wait')
        self.assertEqual(entry['want'], 8.5)
        self.assertIn("The book caught up. I'd want 8.5 before I took the over.", prep_list.text(entry, DAY))

    def test_a_teammate_who_was_still_playing_is_never_the_reason(self):
        # Dec 2: the first version credited Zach Edey, who played three of the five games since the change.
        mate = {'100': ('Zach Edey', 'F', lambda i: None if i == 10 else 20)}
        entry, = find([row(8.5)], season(mate=mate))
        self.assertEqual(entry['because'], [])
        self.assertNotIn('Edey', prep_list.text(entry, DAY))
        guard = {'100': ('Ja Morant', 'G', lambda i: 30 if i < 8 else None)}
        entry, = find([row(8.5)], season(mate=guard))
        self.assertEqual(entry['because'], [])                    # a guard out does not explain a forward's minutes

    def test_a_teammate_coming_back_puts_the_job_in_doubt(self):
        boxes = season()
        self.assertEqual(find([row(8.5)], boxes, injuries={}), [])                         # off the report: expected back
        maybe = {'gameAvailability': {'9': {'rows': [dict(INJURIES['gameAvailability']['9']['rows'][0], status='Questionable')]}}}
        entry, = find([row(8.5)], boxes, injuries=maybe)
        self.assertIn("If Boozer sits again, I lean over. If he's back, I'm off it.", prep_list.text(entry, DAY))

    def test_no_change_old_news_a_hold_his_own_listing_or_a_posted_play_means_no_row(self):
        good = season()
        self.assertEqual(find([row(8.5)], season(before=(30,) * 8)), [])
        self.assertEqual(find([row(8.5)], season(since=(31,) * 8, lately=(10,) * 8)), [])  # his normal job by now
        self.assertEqual(find([row(8.5, hold='Availability: Out')], good), [])
        listed = {'gameAvailability': {'9': {'rows': [{'athleteId': '1', 'team': '29', 'status': 'Questionable'}]}}}
        self.assertEqual(find([row(8.5)], good, injuries=listed), [])
        self.assertEqual(find([row(8.5)], good, taken={('9', '1')}), [])
        self.assertEqual(find([row(2.5)], good), [])                                       # too far from the book

    def test_one_post_per_slot_and_the_second_needs_a_lean_on_someone_else(self):
        def post(log, now=NOW, line=8.5):
            return prep_list.post(log, now, rows=[row(line)], injuries=INJURIES, boxes=season(), games=GAMES, quotes=[],
                                  taken=set())
        made = post({'posts': []})
        self.assertEqual((made['key'], made['kind']), ('prep:NBA:2026-12-02', 'list'))
        sent = {'posts': [{'id': made['key'], 'queuedText': made['text']}]}
        later = datetime(2026, 12, 2, 20, 0, tzinfo=timezone.utc)                          # 3 PM Eastern
        self.assertIsNone(post(sent))                                                      # the second is not open yet
        self.assertIsNone(post(sent, later))                                               # same player
        other = {'posts': [{'id': made['key'], 'queuedText': 'Allen Graves went from 14 minutes a night to 30'}]}
        self.assertEqual(post(other, later)['key'], 'prep:NBA:2026-12-02:2')
        self.assertIsNone(post(other, later, line=10.5))                          # no lean, no second post
        self.assertIsNone(post({'posts': []}, datetime(2026, 12, 1, 17, tzinfo=timezone.utc)))


if __name__ == '__main__':
    unittest.main()
