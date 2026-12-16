"""Reconcile the separate NBA Trial public record against its append-only publications."""
import json
from pathlib import Path
import boxscores
import nba_trial
import nba_trial_runtime as runtime


def audit(payload,root=nba_trial.STORE, *, delivered):
 issues=list(boxscores.verify(root));saved=runtime.rows(root)
 pub=[r for r in saved if r.get('type')=='publish'];ids=set();days={};events={}
 for p in pub:
  day=boxscores.instant(p['kickoff']).astimezone(nba_trial.EASTERN).date()
  if p['id'] in ids:issues.append('published ID rewritten')
  published=boxscores.instant(p['publishedAt'])
  ordinary=nba_trial.nba_pick_policy.active(published)
  days.setdefault(day,[]).append(p)
  # The same owner-approved replacements admission allows (nba_pick_policy.REPLACED): a failed posted play stays
  # graded, and one replacement may share its game and sit over the ordinary daily cap.
  replaced=nba_trial.nba_pick_policy.REPLACED.get(day.isoformat(),frozenset())
  if ordinary and any(other['id'] not in replaced and not nba_trial.same_game_straights(p,published,other)
                     for other in events.get((day,p.get('eventId')),[])):issues.append('more than one NBA pick per game')
  if ordinary and p.get('series')!='NBA Picks':issues.append('new NBA pick category mismatch')
  if p.get('riskUnits')!=nba_trial.staking.expected(p) or p.get('league')!='NBA':issues.append('stake/league mismatch')
  if p.get('marketType')=='player':
   import nba_prop_release,nba_prop_probability,nba_reviewed_props
   proof=p.get('propEvidence') or {}
   if p.get('selectionMethod')==nba_reviewed_props.METHOD:
    if not nba_reviewed_props.audit_original(p):issues.append('NBA sourced admission evidence missing or invalid')
   elif (p.get('stat') not in nba_prop_release.STATS or p.get('period')!='full_game'
       or p.get('book')!='DraftKings' or not p.get('athleteId') or not p.get('player')
       or p.get('model')!=nba_prop_probability.VERSION
       or proof.get('adapter')!=nba_prop_release.VERSION or not proof.get('specHash')
       or proof.get('games',0)<30 or proof.get('easternDates',0)<5
       or not nba_prop_probability.numeric(proof.get('bookReturnLower95')) or proof['bookReturnLower95']<=0
       or proof.get('evidenceHash')!=nba_prop_probability.digest({k:v for k,v in proof.items() if k!='evidenceHash'})):
    issues.append('NBA prop frozen admission evidence missing or invalid')
  ids.add(p['id']);events.setdefault((day,p.get('eventId')),[]).append(p)
 for day,plays in days.items():
  limit=max(nba_trial.nba_pick_policy.daily_cap(boxscores.instant(p['publishedAt'])) for p in plays)
  limit+=len(nba_trial.nba_pick_policy.REPLACED.get(day.isoformat(),frozenset()))
  if len(plays)>limit:issues.append('NBA daily pick cap exceeded')
 receipts={row['id']:row for row in delivered}
 focus=runtime.current_plays(plays=[p for p in pub if p['id'] in receipts]);focusids={p['id'] for p in focus}
 expected=nba_trial.snapshot([r for r in saved if r.get('id') in focusids
                              and (r['type']!='settle' or r.get('settledAt')==receipts[r['id']].get('settledAt'))])
 actual=payload.get('trial',{}).get('record',{})
 for key in ('win','loss','push','graded','units'):
  if actual.get(key)!=expected[key]:issues.append('public NBA Trial '+key+' differs')
 visible=[p['id'] for p in sorted(focus,key=lambda p:p['publishedAt'])[-20:]]
 plays=payload.get('trial',{}).get('plays',[])
 if sorted(p['id'] for p in plays)!=sorted(visible):issues.append('public NBA Trial IDs differ')
 fields=('line','odds','book','riskUnits','result','actual')
 if any(any(p.get(field)!=receipts[p['id']].get(field) for field in fields)
        for p in plays if p['id'] in receipts):issues.append('NBA Today and Results pick terms differ')
 return {'publicationsChecked':len(pub),'issues':issues}


if __name__=='__main__':
 folder=Path(__file__).resolve().parents[1]/'site/data/app'
 delivered=json.loads((folder/'record.json').read_text())['nbaPicks']
 result=audit(json.loads((folder/'nba.json').read_text()),delivered=delivered);print(json.dumps(result));raise SystemExit(bool(result['issues']))
