import copy
import json
import sys
import tempfile
import unittest
import socket
from urllib.error import URLError
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import nba_capture
import nba_official_availability as official

NOW=datetime(2026,10,27,12,30,tzinfo=timezone.utc)
REPORTED=datetime(2026,10,27,12,tzinfo=timezone.utc)
SOURCE='https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-10-27_08_00AM.pdf'
TEXT='''Injury Report: 10/27/26 08:00 AM
Game Date    Game Time    Matchup    Team    Player Name    Current Status    Reason
10/27/2026    07:30 (ET)    BKN@BOS    Brooklyn Nets    Player, Test    Out    G League - Two-Way
    Boston Celtics    Other, Real    Available    Injury/Illness - Finger
Page 1 of 2
Injury Report: 10/27/26 08:00 AM
Game Date    Game Time    Matchup    Team    Player Name    Current Status    Reason
10/28/2026    07:30 (ET)    BKN@BOS    Brooklyn Nets    NOT YET SUBMITTED
    Boston Celtics    NOT YET SUBMITTED
Page 2 of 2
'''


def fixtures():
    games=[dict(providerId=str(day),season=2027,kickoff=f'2026-10-{day}T23:30:00Z',teams={
        'away':dict(id='17',name='Brooklyn Nets',abbreviation='BKN'),
        'home':dict(id='2',name='Boston Celtics',abbreviation='BOS')}) for day in (27,28)]
    rosters={t:dict(team=t,season=2027,retrievedAt='2026-10-27T11:00:00Z',players=[dict(id=p,name=n)])
             for t,p,n in [('17','1','Test Player'),('2','2','Real Other')]}
    return games,rosters


class OfficialAvailabilityTests(unittest.TestCase):
    def test_official_comma_suffix_matches_only_exact_current_roster_identity(self):
        for name in ('Udeh, Jr., Ernest','Udeh Jr., Ernest'):
            with self.subTest(name=name):
                games,rosters=fixtures()
                rosters['17']['players']=[dict(id='5106261',name='Ernest Udeh Jr.')]
                report=official.parse(TEXT.replace('Player, Test',name),games,rosters,REPORTED,NOW,SOURCE)
                team=next(t for t in report['teams'] if t['eventId']=='27' and t['team']=='17')
                self.assertEqual(team['rows'][0]['athleteId'],'5106261')
                self.assertEqual(team['rows'][0]['status'],'Out')
                self.assertEqual(team['unmapped'],[])

    def test_a_name_filed_in_the_other_order_is_the_same_player(self):
        # The NBA files "Yang, Hansen" and ESPN lists "Yang Hansen"; every Portland pick was held over it.
        for roster,ids in (([dict(id='5217746',name='Yang Hansen')],['5217746']),
                           ([dict(id='1',name='Yang Hansen'),dict(id='2',name='Hansen Yang')],['2']),
                           ([dict(id='1',name='Yang Hansen'),dict(id='2',name='Yang Hansen')],[]),
                           ([dict(id='1',name='Yang Han')],[])):
            with self.subTest(roster=roster):
                games,rosters=fixtures();rosters['17']['players']=roster
                report=official.parse(TEXT.replace('Player, Test','Yang, Hansen'),games,rosters,REPORTED,NOW,SOURCE)
                team=next(t for t in report['teams'] if t['eventId']=='27' and t['team']=='17')
                self.assertEqual([r['athleteId'] for r in team['rows']],ids)
                self.assertEqual(team['unmapped'],[] if ids else ['Yang, Hansen'])

    def test_suffix_repair_does_not_infer_nicknames_or_ambiguous_names(self):
        for name,roster_name in [('Cenac Jr., Christopher','Chris Cenac Jr.'),
                                 ('Udeh, Ernest, Jr.','Ernest Udeh Jr.')]:
            with self.subTest(name=name):
                games,rosters=fixtures();rosters['17']['players']=[dict(id='1',name=roster_name)]
                report=official.parse(TEXT.replace('Player, Test',name),games,rosters,REPORTED,NOW,SOURCE)
                team=next(t for t in report['teams'] if t['eventId']=='27' and t['team']=='17')
                self.assertEqual(team['rows'],[])
                self.assertEqual(team['unmapped'],[name])

    def test_wrapped_transport_diagnostics_are_typed_and_private(self):
        cases = [(TimeoutError('private-token'), 'Official report request timed out'),
                 (socket.gaierror('private-token'), 'Official report host lookup failed'),
                 ('https://secret.example/private-token', 'Official report connection unavailable')]
        for cause, reason in cases:
            with self.subTest(reason=reason):
                error = URLError(cause)
                error.official_stage = 'listing'
                result = official.failure(error, NOW)
                self.assertEqual(result['state'], 'unavailable')
                self.assertEqual(result['stage'], 'listing')
                self.assertEqual(result['reason'], reason)
                self.assertNotIn('private-token', json.dumps(result))

    def test_failed_listing_identifies_stage_without_requesting_pdf(self):
        class FailedListing:
            def __init__(self): self.calls = []
            def report_index(self, url):
                self.calls.append('listing')
                raise URLError(TimeoutError('private-token'))
            def raw(self, url):
                self.calls.append('pdf')
                raise AssertionError('No PDF after failed listing')
        budget = FailedListing()
        with self.assertRaises(URLError) as caught:
            official.capture(budget, [], Path('/unused'), official.PUBLISHED_LINKS_FROM)
        self.assertEqual(budget.calls, ['listing'])
        self.assertEqual(official.failure(caught.exception, NOW)['stage'], 'listing')

    def report(self,text=TEXT):
        games,rosters=fixtures()
        r=official.parse(text,games,rosters,REPORTED,NOW,SOURCE)
        r.update(league='NBA',season=2027)
        return r

    # Dec 14, 2:30 PM (pdftotext -layout): a wrapped reason printed half above and half below its row.
    DEC14='''                                         Injury Report: 12/14/26 02:30 PM

Game Date    Game Time    Matchup   Team                       Player Name         Current Status   Reason

12/14/2026   07:00 (ET)   BKN@DET   Brooklyn Nets              Jefferson, Joshua   Out              G League - On Assignment

                                                                                                    Injury/Illness - Bilateral Patellar
                                                               Murphy III, Trey    Out
                                                                                                    Tendinopathy Injury Management

                                                                                                    Injury/Illness - Right Knee
                                    Detroit Pistons            Cunningham, Cade    Out
                                                                                                    Tendinopathy

                                                                                                    Injury/Illness - Right Hamstring
                                                               Duren, Jalen        Doubtful
                                                                                                    Strain, Left Ankle Sprain

                                                               Green, Javonte      Out              Injury/Illness - Left Adductor Strain

                                                         Page 1 of 1
'''

    def dec14(self, text=None):
        at=datetime(2026,12,14,19,30,tzinfo=timezone.utc)
        source='https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-14_02_30PM.pdf'
        games=[dict(providerId='77',season=2027,kickoff='2026-12-15T00:00:00Z',teams={
            'away':dict(id='17',name='Brooklyn Nets',abbreviation='BKN'),
            'home':dict(id='8',name='Detroit Pistons',abbreviation='DET')})]
        people={'17':[('1','Joshua Jefferson'),('2','Trey Murphy III')],
                '8':[('3','Cade Cunningham'),('4','Jalen Duren'),('5','Javonte Green')]}
        rosters={t:dict(team=t,season=2027,retrievedAt='2026-12-14T18:00:00Z',players=[dict(id=i,name=n) for i,n in ps])
                 for t,ps in people.items()}
        report=official.parse(text or self.DEC14,games,rosters,at,at+timedelta(minutes=4),source)
        return {t['team']:t for t in report['teams']},official.merge([],report,games)['77']

    def test_wrapped_reason_with_a_comma_is_not_a_player_row(self):
        teams,merged=self.dec14()
        self.assertEqual({r['name']:r['status'] for r in teams['8']['rows']},
                         {'Cade Cunningham':'Out','Jalen Duren':'Doubtful','Javonte Green':'Out'})
        self.assertEqual(len(teams['17']['rows']),2)
        self.assertEqual(teams['8']['unmapped'],[])
        self.assertFalse(merged['teamHolds'])

    def test_reason_continuations_with_status_words_or_commas_are_reason_text(self):
        pad=' '*100
        for fragment in ('Out for season','Doubtful, Out for season','Available, then Out','Questionable'):
            with self.subTest(fragment=fragment):
                teams,merged=self.dec14(self.DEC14.replace(pad+'Strain, Left Ankle Sprain',pad+fragment))
                self.assertEqual(next(r['status'] for r in teams['8']['rows'] if r['name']=='Jalen Duren'),'Doubtful')
                self.assertFalse(merged['teamHolds'])

    def test_unreadable_player_row_holds_only_its_team(self):
        # A name or status split across lines cannot be read; Detroit is held, Brooklyn still clears.
        for old,new in (('Duren, Jalen        Doubtful','Duren, Jalen'),
                        ('Duren, Jalen        Doubtful','Duren,              Doubtful\n'+' '*63+'Jalen'),
                        ('Duren, Jalen        Doubtful','Duren, Jalen        Sidelined')):
            with self.subTest(new=new):
                teams,merged=self.dec14(self.DEC14.replace(old,new))
                self.assertEqual(set(merged['teamHolds']),{'8'})
                self.assertNotIn('Jalen Duren',[r['name'] for r in teams['8']['rows']])
                self.assertEqual(len(teams['17']['rows']),2)
        with self.assertRaises(ValueError):   # a player row before any team cannot be placed at all
            self.dec14(self.DEC14.replace('BKN@DET   Brooklyn Nets              Jefferson','BKN@DET                              Jefferson'))

    def test_single_space_structural_boundaries_still_read_the_fixture(self):
        text=self.DEC14.replace('12/14/2026   07:00 (ET)   BKN@DET   Brooklyn Nets              Jefferson',
                                '12/14/2026 07:00 (ET) BKN@DET Brooklyn Nets Jefferson')
        text=text.replace('Detroit Pistons            Cunningham','Detroit Pistons Cunningham')
        teams,merged=self.dec14(text)
        self.assertEqual([r['name'] for r in teams['17']['rows']],['Joshua Jefferson','Trey Murphy III'])
        self.assertEqual(len(teams['8']['rows']),3)
        self.assertFalse(merged['teamHolds'])

    def test_missing_page_cannot_clear_the_team_printed_on_it(self):
        two=TEXT.replace('    Boston Celtics    Other, Real    Available    Injury/Illness - Finger\n','')
        with self.assertRaises(ValueError):
            self.report(two.replace('Page 2 of 2\n',''))          # page 2 announced, never read
        with self.assertRaises(ValueError):
            self.report(two.replace('Page 2 of 2','Page 2 of 3'))
        games,_=fixtures()
        unfooted=self.report(two.replace('Page 1 of 2\n','').replace('Page 2 of 2\n',''))
        self.assertIsNone(unfooted['pages'])
        self.assertIn('2',official.merge([],unfooted,games)['27']['teamHolds'])   # no proof every page was read
        self.assertFalse(official.merge([],self.report(two),games)['27']['teamHolds'])

    def test_report_time_selects_one_completed_quarter_with_no_probing(self):
        url,at=official.report_url(NOW)
        self.assertTrue(url.endswith('_08_15AM.pdf'))
        self.assertEqual(at,datetime(2026,10,27,12,15,tzinfo=timezone.utc))
        url,at=official.report_url(datetime(2026,11,2,5,5,tzinfo=timezone.utc))
        self.assertTrue(url.endswith('2026-11-01_11_45PM.pdf'))
        self.assertLess(at,datetime(2026,11,2,5,5,tzinfo=timezone.utc))

    def test_todays_submitted_report_is_separate_from_tomorrows_unsubmitted_report(self):
        games,_=fixtures();report=self.report();merged=official.merge([],report,games)
        self.assertFalse(merged['27']['teamHolds'])
        self.assertEqual(len(merged['27']['rows']),2)
        self.assertEqual(set(merged['28']['teamHolds']),{'17','2'})
        snapshot=dict(rows=[],official=report,gameAvailability=merged)
        self.assertFalse(nba_capture.availability_for_game(snapshot,games[0],NOW)[1])
        self.assertTrue(nba_capture.availability_for_game(snapshot,games[1],NOW)[1])

    def test_a_team_left_off_a_game_day_report_that_covers_its_game_has_nobody_listed(self):
        text=TEXT.replace('    Boston Celtics    Other, Real    Available    Injury/Illness - Finger\n','')
        games,_=fixtures();report=self.report(text)
        merged=official.merge([],report,games)
        self.assertFalse(merged['27']['teamHolds'])            # Boston has nobody listed, so nothing holds
        self.assertEqual(set(merged['28']['teamHolds']),{'17','2'})   # tomorrow is still NOT YET SUBMITTED
        espn=[dict(team='2',athleteId='2',status='Out',date='2026-10-27T11:00:00Z')]
        held=official.merge(espn,report,games)['27']
        # ESPN says Out and the league says nothing: that player is held by his own listing, not his team (Dec 16)
        self.assertFalse(held['teamHolds'])
        self.assertIn(('2','Out'),{(r['athleteId'],r['status']) for r in held['rows']})
        self.assertEqual(held['conflicts'][0]['athleteId'],'2')
        tomorrow=dict(report,reportedAt='2026-10-26T16:00:00Z')
        self.assertIn('2',official.merge([],tomorrow,games)['27']['teamHolds'])   # not a game-day report

    def test_available_can_supersede_older_out_but_not_newer_or_undated_disagreement(self):
        games,_=fixtures();report=self.report()
        old=dict(team='2',athleteId='2',status='Out',date='2026-10-27T10:00:00Z')
        self.assertFalse(official.merge([old],report,games)['27']['teamHolds'])
        for stamp in ('2026-10-27T12:15:00Z',None,'bad'):
            merged=official.merge([dict(old,date=stamp)],report,games)['27']
            self.assertFalse(merged['teamHolds'])              # Dec 16: the player, not the team
            held={r['athleteId'] for r in merged['rows'] if nba_capture.player_hold(r.get('status'))}
            self.assertIn('2',held)
            # The newer ESPN row replaces the league's "Available" row: one status per player (Gemini review)
            self.assertEqual([r['status'] for r in merged['rows'] if r['athleteId']=='2'],['Out'])
        missing=dict(old,athleteId='missing')
        merged=official.merge([missing],report,games)['27']
        self.assertFalse(merged['teamHolds'])
        self.assertIn('missing',{r['athleteId'] for r in merged['rows'] if nba_capture.player_hold(r.get('status'))})

    def test_probable_does_not_hold_a_player_prop_but_questionable_does(self):
        for status in ('Available','Active','Probable',' probable ',None,''):
            self.assertFalse(nba_capture.player_hold(status))
        for status in ('Out','Doubtful','Questionable','Day-To-Day','Unknown','NOT YET SUBMITTED'):
            self.assertTrue(nba_capture.player_hold(status))
        self.assertTrue(nba_capture.blocks_availability('Probable'))   # team models still read any listing

    def test_clock_identity_future_stale_and_missing_columns_hold(self):
        games,rosters=fixtures()
        for text,at,now,source in ((TEXT,REPORTED+timedelta(minutes=15),NOW,SOURCE),
            (TEXT,REPORTED,REPORTED-timedelta(seconds=1),SOURCE),
            (TEXT,REPORTED,NOW+timedelta(hours=2),SOURCE),
            (TEXT.replace('Current Status','Missing'),REPORTED,NOW,SOURCE),
            (TEXT,REPORTED,NOW,'https://example.com/fake.pdf'),
            (TEXT.replace('07:30','08:00'),REPORTED,NOW,SOURCE)):
            with self.assertRaises(ValueError):official.parse(text,games,rosters,at,now,source)
        broken=copy.deepcopy(rosters);broken['2']['players']*=2
        r=official.parse(TEXT,games,broken,REPORTED,NOW,SOURCE)
        self.assertTrue(official.merge([],r,games)['27']['teamHolds'])

    def test_malformed_status_blank_submission_and_missing_reader_fail_closed(self):
        # An unknown status holds that team only; the other team's submission still counts.
        games,_=fixtures();bad=self.report(TEXT.replace('Available','Something Else'))
        self.assertEqual(set(official.merge([],bad,games)['27']['teamHolds']),{'2'})
        r=self.report(TEXT.replace('Other, Real    Available    Injury/Illness - Finger',''))
        games,_=fixtures();self.assertTrue(official.merge([],r,games)['27']['teamHolds'])
        with patch.object(official.shutil,'which',return_value=None):
            with self.assertRaises(ValueError):official.extract(b'%PDF-1.4')
        with patch.object(official.shutil,'which',return_value='/usr/bin/pdftotext'):
            with self.assertRaises(ValueError):official.extract(b'not PDF')

    def test_official_pdf_shares_the_same_budget_and_domain_guard(self):
        b=nba_capture.Budget(requests=1,fetch=lambda _:b'%PDF-1.4',sleep=lambda _:None)
        self.assertEqual(b.raw(SOURCE),b'%PDF-1.4')
        with self.assertRaises(TimeoutError):b(nba_capture.INJURIES)
        b=nba_capture.Budget(fetch=lambda _:b'%PDF-1.4',sleep=lambda _:None)
        with self.assertRaises(ValueError):b.raw('https://example.com/report.pdf')
        self.assertEqual(b.requests,0)

    def test_unavailable_tampered_or_future_official_snapshot_is_not_healthy(self):
        games,_=fixtures();report=self.report();snapshot=dict(rows=[],official=report,gameAvailability=official.merge([],report,games))
        for change in ({'state':'unavailable'},{'reportedAt':'2026-10-27T13:00:00Z'},
                       {'source':'https://example.com/fake.pdf'},{'season':2026}):
            bad=copy.deepcopy(snapshot);bad['official'].update(change)
            self.assertTrue(nba_capture.availability_for_game(bad,games[0],NOW)[1])
        self.assertTrue(nba_capture.availability_for_game({'rows':[]},games[0],NOW)[1])

    def test_official_report_age_hold_explains_the_existing_exact_boundary(self):
        games,_=fixtures();report=self.report()
        snapshot=dict(rows=[],official=report,gameAvailability=official.merge([],report,games))
        boundary=REPORTED+timedelta(hours=1)
        self.assertFalse(nba_capture.availability_for_game(snapshot,games[0],boundary,max_hours=1)[1])
        rows,holds=nba_capture.availability_for_game(snapshot,games[0],boundary+timedelta(seconds=13),max_hours=1)
        self.assertEqual(set(holds.values()),{'Official NBA report is older than 60 minutes'})
        self.assertEqual(rows,[])
        future=copy.deepcopy(snapshot)
        future['official']['reportedAt']=(NOW+timedelta(seconds=1)).isoformat()
        _,holds=nba_capture.availability_for_game(future,games[0],NOW,max_hours=1)
        self.assertEqual(set(holds.values()),{'Official NBA report time is in the future'})

    def test_capture_to_trial_keeps_official_report_and_fails_closed_on_reader_error(self):
        import nba_trial_runtime
        games,rosters=fixtures()
        for g in games:
            g.update(id='NBA-'+g['providerId'],status='scheduled',seasonType='regular-season')
        # Available is an explicit status; no injuries inferred from an empty feed.
        text=TEXT.replace('08:00 AM','08:15 AM').replace('Player, Test    Out','Player, Test    Available')
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'rosters').mkdir()
            for team,roster in rosters.items():
                (root/'rosters'/f'{team}.json').write_text(json.dumps(roster))
            urls=[]
            def fetch(url):
                urls.append(url)
                if url.endswith('.pdf'):return b'%PDF-1.4'
                return {'injuries':[],'season':{'year':2027}} if url==nba_capture.INJURIES else {}
            def run():
                with patch.object(nba_capture.sports_refresh,'normalize',return_value=games):
                    return nba_capture.step(NOW,root,budget=nba_capture.Budget(fetch=fetch,sleep=lambda _:None),clock=lambda:NOW)
            with patch.object(official,'extract',return_value=text):result=run()
            self.assertNotIn('official-availability-unavailable',result['errors'])
            self.assertEqual(sum(u.endswith('.pdf') for u in urls),1)
            snapshot=json.loads((root/'injuries-current.json').read_text())
            self.assertFalse(nba_capture.availability_for_game(snapshot,games[0],NOW)[1])
            coverage={}
            nba_trial_runtime.candidates(NOW,root,history=[],diagnostics=coverage)
            self.assertEqual(coverage['eligibleGames'],1)
            self.assertNotIn('Official NBA availability unavailable',coverage['holds'])
            self.assertEqual(len(list((root/'official-availability').glob('*.jsonl'))),1)
            # A fresh, empty ESPN response cannot turn a failed official read healthy.
            with patch.object(official,'extract',side_effect=ValueError('reader unavailable')):result=run()
            self.assertIn('official-availability-unavailable',result['errors'])
            snapshot=json.loads((root/'injuries-current.json').read_text())
            self.assertTrue(nba_capture.availability_for_game(snapshot,games[0],NOW)[1])
            coverage={}
            nba_trial_runtime.candidates(NOW,root,history=[],diagnostics=coverage)
            self.assertEqual(coverage['eligibleGames'],0)


    def test_http_failure_is_actionable_without_leaking_exception_content_or_retrying(self):
        from urllib.error import HTTPError
        games, _ = fixtures()
        for game in games:
            game.update(id='NBA-'+game['providerId'],status='scheduled',seasonType='regular-season')
        calls=[]
        def fetch(url):
            calls.append(url)
            if url.endswith('.pdf'):
                raise HTTPError('https://private.invalid/?token=secret',403,'secret response',{},None)
            return {'injuries':[],'season':{'year':2027}} if url==nba_capture.INJURIES else {}
        with tempfile.TemporaryDirectory() as folder, patch.object(nba_capture.sports_refresh,'normalize',return_value=games):
            root=Path(folder)
            result=nba_capture.step(NOW,root,budget=nba_capture.Budget(fetch=fetch,sleep=lambda _:None),clock=lambda:NOW)
            snapshot=json.loads((root/'injuries-current.json').read_text())
            failed=snapshot['official']
            self.assertEqual(failed['state'],'unavailable')
            self.assertEqual(failed['httpStatus'],403)
            self.assertEqual(failed['attemptedAt'],'2026-10-27T12:30:00Z')
            self.assertEqual(failed['source'],official.report_url(NOW)[0])
            self.assertNotIn('secret',json.dumps(result))
            self.assertNotIn('private.invalid',json.dumps(snapshot))
            self.assertEqual(sum(url.endswith('.pdf') for url in calls),1)
            self.assertEqual(result['officialAvailability'],failed)
            self.assertTrue(nba_capture.availability_for_game(snapshot,games[0],NOW)[1])
            self.assertEqual(list((root/'official-availability').glob('*.jsonl')),[])

    def test_reader_and_parse_failures_do_not_become_participation_evidence(self):
        import subprocess
        for error, reason in [(ValueError('private body'),'Official report could not be verified'),
                              (ValueError('Official injury PDF reader unavailable'),'Official report PDF reader unavailable'),
                              (subprocess.TimeoutExpired('private command',10),'Official report PDF extraction failed'),
                              (TimeoutError('private URL'),'Official report request timed out')]:
            result=official.failure(error,NOW)
            self.assertEqual(result['state'],'unavailable')
            self.assertEqual(result['reason'],reason)
            self.assertNotIn('private',json.dumps(result))


if __name__=='__main__':unittest.main()
