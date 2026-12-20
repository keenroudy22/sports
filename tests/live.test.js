const {test} = require('node:test');
const assert = require('node:assert/strict');
const L = require('../site/live.js');
const T = require('../site/app-ticker.js');
test('pregame quotes preserve exact side/line/price and never appear in play',()=>{
  const c={odds:[{provider:{name:'DraftKings'},moneyline:{home:{close:{odds:'-192'}}},pointSpread:{away:{close:{line:'+1.5',odds:'-155'}}},total:{over:{close:{line:'o5.5',odds:'-122'}}}}]};
  assert.deepEqual(L.pregameOdds(c,'scheduled').rows,[{side:'home',market:'ML',price:-192},{side:'away',market:'Spread',line:1.5,price:-155},{side:'over',market:'Total',line:5.5,price:-122}].sort((a,b)=>['away','home','over'].indexOf(a.side)-['away','home','over'].indexOf(b.side)));
  assert.equal(L.pregameOdds(c,'in_progress'),null);assert.equal(L.pregameOdds(c,'final'),null);
  assert.equal(L.pregameOdds({odds:[]},'scheduled'),null);
});
test('score cache is nonblocking, deduplicates and backs off failed requests without faking freshness', async () => {
  let clock=100000,calls=0,fail=false;
  const c=L.createCache({now:()=>clock,fetcher:async()=>{calls++; if(fail) throw Error('offline'); return {ok:true,json:async()=>({events:[{id:1}]})};}});
  assert.equal(c.read('a','url',x=>x),null);
  c.read('a','url',x=>x); await c.pending.get('a');
  assert.equal(calls,1); assert.equal(c.rows.get('a').at,100000);
  clock+=46000;fail=true;c.read('a','url',x=>x); await c.pending.get('a');
  const stale=c.read('a','url',x=>x);
  assert.equal(calls,2);assert.equal(stale.at,100000);assert.equal(stale.failed,true);
  assert.equal(L.freshness(stale,clock),'stale');assert.equal(stale.games.length,1);
  c.read('never','url',x=>x);await c.pending.get('never');
  assert.equal(L.freshness(c.rows.get('never'),clock),'unavailable');
});
test('new games enter the browser and midnight remains Eastern',()=>{
  assert.equal(L.dayOf('2026-10-05T02:30:00Z'),'2026-10-04');
  const g={providerId:'new',kickoff:'2026-10-05T02:30:00Z',teams:{home:{score:2},away:{score:1}}};
  const rows=L.mergeGames([],{at:100000,games:[g]},'2026-10-04');
  assert.equal(rows.length,1);assert.equal(rows[0].scores.home,2);
  assert.equal(L.mergeGames([],{at:100000,games:[g]},'2026-10-05').length,0);
});
test('ticker reads live box scores and says exactly what each play still needs', () => {
  const nba = {boxscore:{players:[{statistics:[{keys:['minutes','points','rebounds','assists','threePointFieldGoalsMade-threePointFieldGoalsAttempted'],athletes:[{athlete:{id:'9'},stats:['30','18','7','4','3-8']}]}]}]}};
  assert.equal(T.boxStat(nba,'NBA','9','ast'),4); assert.equal(T.boxStat(nba,'NBA','9','fg3m'),3); assert.equal(T.boxStat(nba,'NBA','9','pra'),29);
  assert.equal(T.boxStat(nba,'NBA','1','ast'),null);
  const nfl = {boxscore:{players:[{statistics:[{name:'receiving',keys:['receptions','receivingYards'],athletes:[{athlete:{id:'5'},stats:['2','31']}]},{name:'rushing',keys:['rushingAttempts','rushingYards'],athletes:[]}]}]}};
  assert.equal(T.boxStat(nfl,'NFL','5','recYds'),31); assert.equal(T.boxStat(nfl,'NFL','7','rec'),0);
  const live = {state:'in',detail:'8:12 - 3rd',home:{score:60},away:{score:52}};
  const over = {displayTitle:'Anthony Black OVER 4.5 assists',direction:'over',line:4.5,market:'ast',kickoff:'2026-12-15T00:00:00Z'};
  assert.equal(T.propLine(over,live,4).text,'Anthony Black over 4.5 assists · 4 of 5, 1 to go · 8:12 3rd');
  assert.equal(T.propLine(over,live,5).tone,'win');
  assert.equal(T.propLine(over,{...live,state:'post'},4).tone,'loss');
  const under = {displayTitle:'Josh Cameron UNDER 2.5 receptions',direction:'under',line:2.5,market:'rec'};
  assert.match(T.propLine(under,live,1).text,/1 to spare/); assert.match(T.propLine(under,live,2).text,/none to spare/);
  assert.equal(T.propLine(under,live,3).tone,'loss');
  assert.deepEqual(T.propLine({...over,result:'win'},live,0),{tone:'win',tag:'Cooked',text:'Anthony Black over 4.5 assists'});
  assert.equal(T.propLine(over,null,null).tone,'pre');
});
test('ticker team legs and tickets follow the score, and old results stay honest', () => {
  const g = {state:'in',detail:'Q2',home:{score:10},away:{score:20}};
  assert.equal(T.legLine({title:'Steelers +9.5',market:'spread',direction:'home',line:9.5},g).text,'Steelers +9.5 · down 10, 0.5 short · Q2');
  assert.equal(T.legLine({title:'76ers moneyline',market:'moneyline',direction:'away',line:0},{...g,state:'post'}).tone,'win');
  assert.equal(T.legLine({title:'Under 31.5',market:'total',direction:'under',line:31.5},g).tone,'live');
  const ticket = {id:'t',odds:367,legs:[{title:'A',gameId:'NBA-1',market:'moneyline',direction:'home',result:'win'},{title:'B',gameId:'NBA-2',market:'moneyline',direction:'home'}]};
  const items = T.tickerItems([ticket],{since:{wins:31,losses:26,units:6.75}},new Map());
  assert.equal(items[0].text,'2-leg parlay +367 · 1 of 2 in'); assert.equal(items[1].text,'31-26, +6.8u since Nov 29 · every play graded in public');
  assert.deepEqual(T.tickerItems([{...ticket,result:'loss'}]).map(i => [i.tag, i.text]),[['Burnt','2-leg parlay +367']]);
  assert.ok(items.every(i => !/[\u{1F000}-\u{1FFFF}\u{2600}-\u{27BF}]/u.test(i.tag + i.text)));
  assert.equal(T.summaryUrl('NFL-401873123'),'https://site.web.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873123');
  assert.equal(T.summaryUrl('MLB-1'),'');
});

test('Shake the Pan needs a real shake, flips once, then rests', () => {
  let flips = 0, t = 0;
  const feel = T.shakeDetector(() => { flips += 1; });
  /* A phone reports about 60 times a second; `size` is the peak push in m/s2, `hz` how many times a second it goes back and forth. */
  const move = (ms, size, hz) => { for (const end = t + ms; t < end; t += 16) feel({x: Math.sin(t / 1000 * 2 * Math.PI * hz) * size, y: 9.8, z: 0}, t); };
  move(5000, 5, 2);
  assert.equal(flips, 0, 'walking is not a shake');
  feel({x: 30, y: 9.8, z: 0}, t += 16); move(2000, 0, 1);
  assert.equal(flips, 0, 'one bump is not a shake');
  move(1200, 20, 4);
  assert.equal(flips, 1, 'one shake, one flip');
  move(3000, 0, 1); move(1200, 20, 4);
  assert.equal(flips, 2);
  assert.equal(feel({x: null, y: null, z: null}, t), false, 'a desktop browser with no sensor');
  assert.equal(feel(null, t), false);
});
test('the pan never lands the same play twice in a row and reaches every play', () => {
  assert.equal(T.nextPlay(1, 0), 0);
  for (let showing = 0; showing < 4; showing += 1) {
    const landed = new Set([0, .34, .67, .999].map(r => T.nextPlay(4, showing, () => r)));
    assert.equal(landed.has(showing), false);
    assert.equal(landed.size, 3);
  }
  assert.deepEqual([0, .5, .999].map(r => T.nextPlay(2, -1, () => r)), [0, 1, 1]);
});
