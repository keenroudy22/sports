'use strict';
const {test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const vm=require('node:vm');
const C=require('../site/core.js'),L=require('../site/live.js'),P=require('../site/personal.js');
function load(Clock=Date){const s={module:{exports:{}},exports:{},KRCore:C,KRLive:L,KRPersonal:P,document:{querySelector:()=>null},localStorage:{getItem:()=>null,setItem:()=>{}},console,URL,URLSearchParams,Intl,Date:Clock,Math,Map,Set,Promise,AbortController,TextEncoder,TextDecoder,setTimeout,clearTimeout,setInterval,clearInterval};s.window=s;s.self=s;s.globalThis=s;vm.runInNewContext(fs.readFileSync('site/app.js','utf8'),s);vm.runInNewContext(fs.readFileSync('site/app-games.js','utf8'),s);return s;}
test('NBA games do not fetch player details; player views retain every row and handle detail failure',async()=>{
 const s=load(),api=s.module.exports,seen=[],stamp=new Date().toISOString(),kickoff=new Date(Date.now()+3600000).toISOString();
 const base={games:[],scheduleFresh:true,playerPropsFile:'nba-props.json',playerProps:{availabilityAt:stamp}};
 const rows=Array.from({length:8},(_,i)=>({name:'Player '+i,teamName:'Home',kickoff,sourceAt:stamp,statName:'points',line:4.5,over:-110,under:-110,book:'DraftKings',hold:'Role not confirmed'}));
 let fail=false;
 const views=s.KRGames(api.gamesContext({get:async path=>{seen.push(path);if(fail)throw Error('offline');return {rows};}}));
 await views.nbaToday({data:base,embedded:true,mode:'lines',type:'games'});assert.equal(seen.length,0);
 const html=await views.nbaToday({data:base,embedded:true,mode:'players'});
 assert.deepEqual(seen,['app/nba-props.json']);for(let i=0;i<8;i++)assert.ok(html.includes('Player '+i));
 assert.ok(!base.playerProps.rows,'renderer does not mutate cached overview');
 fail=true;const error=await views.nbaToday({data:base,embedded:true,mode:'players'});
 assert.ok(error.includes('Player comparisons could not be loaded'));assert.ok(!error.includes('Player 0'));
});
test('NBA Today uses the actual lazy app interface and separates historical research from picks',async()=>{const s=load(),api=s.module.exports;const data={heading:'Opening night · October 20',scheduleFresh:true,games:[{seasonType:'regular-season',status:'scheduled',kickoff:'2026-10-20T23:00:00Z',teams:{home:{abbreviation:'NY'},away:{abbreviation:'SA'}},projection:{home:115,away:110,total:225,sparse:true},totalQuote:{line:221.5,over:-110,under:-110,book:'DraftKings',retrievedAt:'2026-10-09T21:00:00Z'}}],trends:[{window:'Last season · regular season',season:2026,name:'Real player',statName:'points',average:20,games:3,values:[18,20,22],dates:['2026-04-01','2026-04-03','2026-04-05']}],prep:[],prepNote:'Current-season games and fresh prices are required.',readiness:{stage:'log',cleanCaptureDays:1,cleanCaptureDaysRequired:14,paperGraded:0,paperGradesRequired:50},trial:{note:'No NBA play has been posted.'}};const ctx=api.gamesContext({get:async path=>{assert.equal(path,'app/nba.json');return data;}});ctx.state.league='NBA';const views=s.KRGames(ctx);views.gamesLive=async()=>'<h2>NBA live scores</h2>';const html=await views.nbaToday();for(const text of ['NBA Today','October 20','Research projection','Last season','NBA picks','No NBA play has been posted','NBA live scores','Saved pregame forecasts and later outcomes are tracked separately from posted picks'])assert.ok(html.includes(text),text);for(const gone of ['Prep List','NBA research cards','Team trends'])assert.ok(!html.includes(gone),gone);assert.doesNotMatch(html,/moves forward only when both evidence gates clear|NFL|College football|did not load/);});
test('NBA-only renderer is selected before generic other-sport cards without touching NHL or MLB',()=>{const source=fs.readFileSync('site/app.js','utf8');assert.match(source,/if \(state\.league === 'NBA'\) return \(await ensureGames\(\)\)\.nbaToday\(\)/);});
test('basketball Edges uses exact fresh prices, respects holds and market filters, and keeps historical totals out', async () => {
 const s=load(),api=s.module.exports, now=Date.now();
 const stamp=new Date(now-60000).toISOString(), kickoff=new Date(now+3600000).toISOString();
 const teams={home:{name:'Home Club',abbreviation:'HOM'},away:{name:'Away Club',abbreviation:'AWY'}};
 const common={teams,kickoff,status:'scheduled',projection:{margin:6,total:220}};
 const nba={...common,id:'NBA-1',providerId:'1',totalQuote:{line:217.5,over:-110,under:-115,book:'FanDuel',retrievedAt:stamp}};
 const cbb={...common,id:'CBB-1',spreadQuote:{homeLine:-3.5,homeOdds:-108,awayOdds:-112,book:'DraftKings',observedAt:stamp},
   firstTotal:{line:123.5,book:'DraftKings',capturedAt:stamp}};
 const row={eventId:'1',athleteId:'42',name:'Verified Guard',stat:'ast',statName:'Assists',line:4.5,side:'under',
   under:-114,book:'FanDuel',sourceAt:stamp,kickoff,projection:{value:3,window:'Last season'},favorite:true,
   last5:{hits:3,games:4},last10:{hits:6,games:8}};
 const feeds={'app/nba.json':{games:[nba]},'app/cbb.json':{games:[cbb]},'app/nba-props.json':{rows:[row,
   {...row,name:'Held Guard',hold:'Questionable'}, {...row,name:'Stale Guard',sourceAt:new Date(now-18000000).toISOString()},
   {...row,name:'Wrong Matchup',eventId:'99'}]}};
 const paths=[];
 const views=s.KRGames(api.gamesContext({maybe:async path=>{paths.push(path);return feeds[path];}}));
 const html=await views.basketballEdges('NBA');
 assert.match(html, /NBA\/42\?stat=ast&amp;line=4\.5&amp;direction=under&amp;book=FanDuel&amp;game=NBA-1/);
 assert.match(html, /is-lean[\s\S]*Verified Guard[\s\S]*4\.5 · U -114/);
 assert.match(html, /217\.5/);
 assert.match(html, /History · L5 3\/4 · L10 6\/8 · last season/);
 assert.doesNotMatch(html, /Held Guard|Stale Guard|Wrong Matchup|chance|expected value/i);
 paths.length=0;
 const games=await views.basketballEdges('CBB',{type:'games',q:'Home Club'});
 assert.deepEqual(paths,['app/cbb.json']);
 assert.match(games, /HOM -6\.0[\s\S]*HOM -3\.5 · -108/);
 assert.doesNotMatch(games, /123\.5|player prices/i);
 assert.doesNotMatch(await views.basketballEdges('NBA',{type:'props',q:'not in slate'}), /Verified Guard/);
});
test('NBA Edges search finds matchup prices beyond the compact slate preview', async () => {
 const s=load(),api=s.module.exports,now=Date.now();
 const kickoff=new Date(now+3600000).toISOString(), sourceAt=new Date(now-60000).toISOString();
 const teams={home:{name:'Home',abbreviation:'HOM'},away:{name:'Away',abbreviation:'AWY'}};
 const game={id:'NBA-41',providerId:'41',kickoff,status:'scheduled',teams};
 const featured={eventId:'41',athleteId:'1',name:'Featured Guard',stat:'pts',statName:'Points',side:'over',
   line:12.5,over:-110,book:'FanDuel',kickoff,sourceAt,projection:{value:13}};
 const extra={...featured,athleteId:'2',name:'Bench Guard',line:8.5,book:'DraftKings'};
 const files={'app/nba.json':{generatedAt:sourceAt,matchupPropEvents:['41'],games:[game]},
   'app/nba-props.json':{generatedAt:sourceAt,rows:[featured]},
   'app/nba-props/41.json':{generatedAt:sourceAt,rows:[featured,extra]}};
 const paths=[];
 const read=async path=>{paths.push(path);return files[path];};
 const views=s.KRGames(api.gamesContext({get:read,maybe:read}));
 assert.doesNotMatch(await views.basketballEdges('NBA',{preview:true}),/Bench Guard/);
 assert.ok(!paths.includes('app/nba-props/41.json'));
 assert.match(await views.basketballEdges('NBA',{type:'props',preview:true,q:'Bench'}),
   /Bench Guard[\s\S]*DraftKings[\s\S]*8\.5/);
 assert.match(await views.basketballEdges('NBA',{type:'props'}),/#player\/NBA\/2\?stat=pts&amp;line=8\.5&amp;direction=over&amp;book=DraftKings&amp;game=NBA-41/);
});
test('NBA delayed schedule snapshots never show past-tip projections or fabricated live scores',async()=>{
 const s=load(),api=s.module.exports,kickoff=new Date().toISOString(),stamp=new Date().toISOString();
 const g={id:'NBA-lag',status:'scheduled',kickoff,teams:{home:{name:'Home',abbreviation:'HOM'},away:{name:'Away',abbreviation:'AWY'}},scores:{home:0,away:0},projection:{home:114,away:110,total:224},totalQuote:{line:220.5,over:-110,under:-110,book:'DraftKings',retrievedAt:stamp}};
 const data={games:[g],scheduleFresh:true},views=s.KRGames(api.gamesContext({get:async()=>data}));
 const html=await views.nbaToday({data,embedded:true,mode:'lines',type:'games'}),summary=views.nbaSummary(data);
 for(const page of [html,summary]){assert.match(page,/Update pending/);assert.match(page,/Tip time passed/);assert.match(page,/#games\/live\?sport=NBA/);assert.doesNotMatch(page,/<small>Projected<\/small>|114|110|224|220.5|nba-comparison|<small>Live<\/small>/);}
 assert.equal(g.status,'scheduled');assert.equal(g.projection.total,224,'source remains unchanged');
 g.status='in_progress';g.scores={home:22,away:20};assert.match(views.nbaSummary(data),/<small>Live<\/small>/);assert.doesNotMatch(views.nbaSummary(data),/Update pending/);
 g.status='final';assert.match(views.nbaSummary(data),/<small>Final<\/small>/);
});
test('NBA current minutes remain distinct from confirmed workload and old production rates',async()=>{
 const s=load(),api=s.module.exports,stamp=new Date().toISOString(),kickoff=new Date(Date.now()+3600000).toISOString();
 const row={name:'Current player',teamName:'Home',kickoff,sourceAt:stamp,rosterAt:stamp,statName:'points',line:15.5,over:-110,under:-110,book:'DraftKings',hold:'Starting role changed this season; current workload review needed',currentRole:{games:2,minutes:[28,32],starts:2,asOf:stamp,source:'https://www.espn.com/boxscore'}};
 const views=s.KRGames(api.gamesContext({get:async()=>({})}));
 const html=await views.nbaToday({data:{games:[],playerProps:{rows:[row]}},embedded:true,mode:'players'});
 for(const word of ['This season’s workload','28 / 32 minutes','2 starts','Roster checked','not tonight’s confirmed minutes','Starting role changed'])assert.ok(html.includes(word),word);
 assert.doesNotMatch(html,/News-aware estimate|FAVORITE PROP|Historical baseline:/);
});
test('NBA board shows both books\' numbers, the fair Vegas chance, leans with daylight, OUT rotation players and the first line we saw',async()=>{
 const s=load(),api=s.module.exports,stamp=new Date().toISOString(),kickoff=new Date(Date.now()+3600000).toISOString();
 const g={id:'NBA-1',kickoff,status:'scheduled',teams:{home:{id:'2',name:'Home',abbreviation:'HOM'},away:{id:'1',name:'Away',abbreviation:'AWY'}},projection:{home:115,away:110,total:224,margin:5,winProb:.64},
  spreadQuote:{homeLine:-3.5,awayLine:3.5,home:-110,away:-110,book:'DraftKings',retrievedAt:stamp},totalQuote:{line:220.5,over:-115,under:-105,book:'DraftKings',retrievedAt:stamp},moneylineQuote:{home:-150,away:130,book:'DraftKings',retrievedAt:stamp},
  firstQuote:{book:'DraftKings',retrievedAt:'2026-11-30T21:00:00Z',homeLine:-2.5,total:222.5},out:{'2':[{name:'Bench Player',status:'Out',minutes:18}]}};
 const ctx=api.gamesContext({get:async()=>({games:[g],modelCheck:{basis:'replayed',seasons:[2025,2026],side:[1138,1193],total:[1209,1220],winner:[1776,865],upset:[160,197]}})});ctx.state.league='NBA';const views=s.KRGames(ctx);
 let html=(await views.games({tab:'upcoming'})).replace(/&#39;/g,"'");
 for(const word of ['<b>HOM -3.5</b>',"Kook'n HOM -5.0",'Lean HOM -3.5','<b>220.5</b>','Lean Over','<b>AWY +130</b>','HOM -150','Kook\'n: <b>HOM 64%</b>','Vegas: <b>HOM 58%</b>','Bench Player <span class="gb-move">18 min</span>','spread HOM -2.5 → HOM -3.5 · total 222.5 → 220.5','<small>Winner picks</small><b>67%</b><i>1,776–865</i>','<small>Upset alerts</small><b>45%</b>','replayed over the 2025–26 seasons'])assert.ok(html.includes(word),word);
 assert.doesNotMatch(html,/Upset alert<\/span>/,'our winner is the Vegas favorite');
 // A 25-minute player out: the replay found our injury-blind reads hold up on those nights, so they stay on and the
 // card says so (Dec 1 study, about 2,700 games); nothing is held.
 g.out={'1':[{name:'Big Star',status:'Out',minutes:34}]};g.projection={...g.projection,margin:-2,winProb:.45};
 let missing=(await views.games({tab:'upcoming'})).replace(/&#39;/g,"'");
 assert.ok(missing.includes('Big Star <span class="gb-move">34 min</span>'),'who is out');
 assert.ok(missing.includes("Our number doesn't adjust for injuries. Replayed over 2,700 NBA games, it picked 68% of winners with a 25-minute player out"));
 assert.ok(missing.includes('Lean AWY +3.5')&&missing.includes('Lean Over'),'leans stay on');
 assert.ok(missing.includes('gb-flag up'),'the upset call stays on');
 assert.ok(/gb-badge">PICK/.test(missing),'the pick is highlighted');
 assert.doesNotMatch(missing,/Held:|Leans held/);
 g.out={'2':[{name:'Bench Player',status:'Out',minutes:18}]};
 assert.doesNotMatch((await views.games({tab:'upcoming'})).replace(/&#39;/g,"'"),/adjust for injuries/,'no note when only a bench player is out');
 g.spreadQuote.retrievedAt=g.totalQuote.retrievedAt=g.moneylineQuote.retrievedAt=new Date(Date.now()-18000000).toISOString();
 html=await views.games({tab:'upcoming'});assert.ok(!html.includes('Lean HOM'));assert.ok(!html.includes('Vegas: '));assert.ok(html.includes('Old line · no lean'));
 g.status='final';g.scores={home:112,away:111};html=await views.games({tab:'final'});
 assert.doesNotMatch(html,/Moneyline: HOM|nba-comparison|Book total|gb-card/);
});
test('NBA matchup marks only the exact posted quote and removes stale research highlights', async () => {
 const s=load(), api=s.module.exports;
 const kickoff=new Date(Date.now()+3600000).toISOString(), sourceAt=new Date().toISOString();
 const game={id:'NBA-1',providerId:'1',status:'scheduled',kickoff,
   teams:{away:{id:'1',name:'Away',abbreviation:'AWY'},home:{id:'2',name:'Home',abbreviation:'HOM'}}};
 const play={athleteId:'11',market:'pts',line:15.5,direction:'over',odds:-110,book:'DraftKings',kickoff,league:'NBA',gameId:'NBA-1',posted:true};
 const row={...play,stat:'pts',eventId:'1',team:'1',name:'Example Player',sourceAt,over:-110,under:-110,favorite:true};
 const ctx=api.gamesContext({get:async path=>{
   if (path==='app/games/NBA-1.json') return {game,research:true,generatedAt:sourceAt,players:[],picks:[play],matchupPropEvents:['1']};
   assert.equal(path,'app/nba-props/1.json');
   return {...props,generatedAt:sourceAt};
 }});
 const props={rows:[row]};
 const views=s.KRGames(ctx);
 const page=()=>views.game({id:game.id});
 assert.match(await page(), /class="pick-tag">Official pick/);
 play.posted=false;
 assert.doesNotMatch(await page(), /class="pick-tag"/);
 play.posted=true;
 for(const changes of [{line:16.5},{book:'FanDuel'},{over:-115}]){
   props.rows=[{...row,...changes}];
   assert.doesNotMatch(await page(), /class="pick-tag"/);
 }
 play.direction='under';
 props.rows=[{...row,line:17.5},{...row,side:'over',last5:{hits:3,games:5}}];
 const official=await page();
 assert.match(official,/line=15\.5&amp;direction=under&amp;book=DraftKings/);
 assert.match(official,/class="pick-tag">Official pick/);
 assert.doesNotMatch(official,/line=17\.5|L5 3\/5 under/);
 play.direction='over';
 props.rows=[{...row,line:16.5,sourceAt:new Date(Date.now()-5*3600000).toISOString()}];
 const stale=await page();
 assert.match(stale,/Earlier quote · checked/);
 assert.match(stale,/line=16\.5/);
 assert.doesNotMatch(stale,/class="lean-tag"|class="pick-tag"/);
});

test('NBA matchup loads its own current prop file, with a full board fallback when needed', async () => {
  const s=load(), api=s.module.exports, seen=[];
  const kickoff=new Date(Date.now()+3600000).toISOString(), generatedAt=new Date().toISOString();
  const teams={away:{id:'1',name:'Away'},home:{id:'2',name:'Home'}};
  const data={games:[{id:'NBA-1',kickoff,teams},{id:'NBA-2',kickoff,teams}],generatedAt,matchupPropEvents:['1']};
  const row={eventId:'1',athleteId:'11',team:'1',name:'Exact Player',stat:'pts',line:15.5,
    book:'DraftKings',over:-110,under:-110,sourceAt:generatedAt};
  const columns=Object.keys(row);
  let shard={generatedAt,columns,values:[columns.map(key=>row[key])]};
  let local = true;
  const views=s.KRGames(api.gamesContext({allPicks:async()=>{ assert.equal(local,false); return []; },get:async path=>{
    if (path.startsWith('app/games/')) {
      if (!local) return null;
      const game = data.games.find(game => path === `app/games/${game.id}.json`);
      return {game, research:true, generatedAt, players:[], picks:[],
        matchupPropEvents:game.id==='NBA-1'?['1']:[]};
    }
    if (path==='app/nba.json') { assert.equal(local,false); return data; }
    if (path==='app/players/NBA.json') return {players:[]};
    seen.push(path);
    return path==='app/nba-props/1.json' ? shard : {rows:[row]};
  }}));
  const page=await views.game({id:'NBA-1'});
  assert.match(page,/#player\/NBA\/11\?stat=pts&amp;line=15\.5/);
  assert.deepEqual(seen.splice(0),['app/nba-props/1.json']);
  assert.doesNotMatch(await views.game({id:'NBA-2'}),/Exact Player/);
  assert.deepEqual(seen,[]);
  shard={generatedAt,columns,values:[['incomplete']]};
  assert.equal(await views.game({id:'NBA-1'}),page);
  assert.deepEqual(seen.splice(0),['app/nba-props/1.json','app/nba-props.json']);
  shard={generatedAt:'stale',rows:[]};
  assert.equal(await views.game({id:'NBA-1'}),page);
  assert.deepEqual(seen.splice(0),['app/nba-props/1.json','app/nba-props.json']);
  local = false;
  assert.equal(await views.game({id:'NBA-1'}),page);
});

test('NBA matchup preserves availability holds across the player’s markets', async () => {
 const s=load(), api=s.module.exports;
 const kickoff=new Date(Date.now()+3600000).toISOString(), sourceAt=new Date().toISOString();
 const game={id:'NBA-1',kickoff,teams:{away:{id:'1',name:'Away'},home:{id:'2',name:'Home'}}};
 const roster={players:[['11','Held Player','G','1','AWY',sourceAt.slice(0,10),12,
   {minutes:31,recentMinutes:[32,29,28],values:{pts:19.2,reb:4.5},recent:{pts:17.6}}]]};
 const row={eventId:'1',athleteId:'11',team:'1',name:'Held Player',stat:'pts',line:18.5,
   book:'DraftKings',over:-110,under:-110,sourceAt,hold:'Availability: Unavailable',projection:null};
 const ctx=api.gamesContext({allPicks:async()=>[],get:async path=>path==='app/nba.json'?{games:[game]}:
   path==='app/nba-props.json'?{rows:[row]}:roster});
 const html=await s.KRGames(ctx).game({id:game.id});
 assert.match(html,/class="badge warn">Unavailable/);
 assert.match(html,/Minutes projection held/);
 assert.match(html,/Recent 32 · 29 · 28/);
 assert.match(html,/#player\/NBA\/11\?stat=pts&amp;line=18\.5&amp;direction=over/);
 assert.match(html,/L5 avg 17\.6/);
 assert.doesNotMatch(html,/19\.2|4\.5|Projection gap|Research lean<\/span>/);
});

test('NBA matchup keeps recent history-only players and their workload in the rotation list', async () => {
 const s=load(), api=s.module.exports;
 const kickoff=new Date(Date.now()+3600000).toISOString(), played=new Date(Date.now()-86400000).toISOString().slice(0,10);
 const game={id:'NBA-1',kickoff,teams:{away:{id:'1',name:'Away'},home:{id:'2',name:'Home'}}};
 const roster={players:[
   ['11','Recent Guard','G','1','AWY',played,2,null,[4,8]],
   ['12','Old Guard','G','1','AWY','2020-01-01',20,null,[15]],
   ['13','Combo Guard','F','1','AWY',played,6,{minutes:24,values:{pts:11,pra:17}}],
 ]};
 const ctx=api.gamesContext({allPicks:async()=>[],get:async path=>path==='app/nba.json'?{games:[game]}:
   path==='app/nba-props.json'?{rows:[]}:roster});
 const html=await s.KRGames(ctx).game({id:game.id});
 const chart='#player/NBA/11?stat=pts&amp;game=NBA-1';
 assert.ok(html.includes(chart));
 assert.match(html,/Recent Guard[\s\S]*Minutes projection held[\s\S]*Recent 4 · 8/);
 assert.doesNotMatch(html,/Old Guard/);
 const extras=html.slice(html.indexOf('Threes & combo markets'));
 assert.match(extras,/Combo Guard/);
 assert.doesNotMatch(extras,/Recent Guard/);
});

test('CBB matchup links recent player history even when the projection is held', async () => {
 const s=load(), api=s.module.exports;
 const kickoff=new Date(Date.now()+3600000).toISOString(), played=new Date(Date.now()-86400000).toISOString().slice(0,10);
 const game={id:'CBB-1',kickoff,teams:{away:{id:'1',name:'Away',abbreviation:'AWY'},home:{id:'2',name:'Home',abbreviation:'HOM'}}};
 const roster={players:[['11','Recent Player','G','1','AWY',played,1,null],['12','Old Player','G','1','AWY','2020-01-01',20,null]]};
 const ctx=api.gamesContext({get:async path=>path==='app/cbb.json'?{games:[game]}:roster});
 const html=await s.KRGames(ctx).game({id:game.id});
 assert.match(html,/Recent Player/);
 assert.match(html,/#player\/CBB\/11\?stat=pts/);
 assert.match(html,/Minutes projection held/);
 assert.doesNotMatch(html,/Old Player/);
});

test('All sports Games merges NBA into day counts, search and finals without college filters hiding it',async()=>{
 const s=load(),api=s.module.exports,stamp=new Date(Date.now()+3600000).toISOString();
 const n={id:'NBA-join',status:'scheduled',kickoff:stamp,teams:{away:{name:'Boston Celtics',abbreviation:'BOS'},home:{name:'Detroit Pistons',abbreviation:'DET'}},projection:{away:110,home:114,total:224,sparse:true}};
 const f={id:'CFB-join',league:'CFB',kickoff:stamp,home:{name:'Home College',abbr:'HC'},away:{name:'Away College',abbr:'AC'},v2:{home:30,away:20,total:50},tier:'mismatch',window:'night'};
 // Keep distinct Eastern dates even when the suite runs just before midnight or across DST.
 const data={games:[n,{...n,id:'NBA-next',kickoff:new Date(Date.parse(stamp)+172800000).toISOString()}]},ctx=api.gamesContext({get:async()=>({games:[f]}),maybe:async path=>path==='app/nba.json'?data:null,withLive:games=>({games,refreshed:{}})});
 ctx.state.league='ALL';ctx.state.games.upDay='all';ctx.state.games.nav={window:'noon',close:true,conf:'all'};
 const views=s.KRGames(ctx);let html=await views.games({});assert.match(html,/Boston Celtics/);assert.match(html,/All · 3/);assert.doesNotMatch(html,/No game matches these filters/);
 ctx.state.games.q='Detroit';html=await views.games({});assert.match(html,/Boston Celtics/);assert.doesNotMatch(html,/Home College/);
 ctx.state.games.q='';data.games=[{...n,status:'final',scores:{away:110,home:114}}];html=await views.games({tab:'final'});assert.match(html,/Boston Celtics/);assert.match(html,/Final/);
 ctx.state.league='CFB';html=await views.games({});assert.doesNotMatch(html,/Boston Celtics/);
});
test('embedded NBA research honors mode, type, query and stale-price boundaries',async()=>{
 const s=load(),api=s.module.exports,stamp=new Date().toISOString(),kickoff=new Date(Date.now()+3600000).toISOString();
 const row={name:'NBA Player',teamName:'Boston Celtics',kickoff,sourceAt:stamp,statName:'points',line:10.5,over:-110,under:-115,book:'DraftKings',hold:'Availability: Out'};
 const data={scheduleFresh:true,games:[],playerProps:{rows:[row]},teamTrends:[{team:{name:'Boston Celtics'},window:'Last season',season:2026,games:10,points:110,allowed:108}]};
 const ctx=api.gamesContext({get:async()=>{throw Error('embedded data should be reused')}}),views=s.KRGames(ctx);
 let html=await views.nbaToday({data,research:true,embedded:true,mode:'lines',type:'props',q:'Boston'});
 assert.match(html,/NBA Player/);assert.doesNotMatch(html,/Matchups & projections|Team trends|id="nba-plays"|NBA Today<\/h1>/);
 html=await views.nbaToday({data,research:true,embedded:true,mode:'trends'});assert.match(html,/Boston Celtics/);assert.doesNotMatch(html,/NBA Player/);
 html=await views.nbaToday({data,research:true,embedded:true,mode:'players',type:'games'});assert.match(html,/NBA Player/);
 html=await views.nbaToday({data,research:true,embedded:true,mode:'lines',q:'no match'});assert.doesNotMatch(html,/NBA Player/);
 data.playerProps.rows=[{...row,sourceAt:new Date(Date.now()-18000000).toISOString()}];html=await views.nbaToday({data,research:true,embedded:true,mode:'players'});assert.doesNotMatch(html,/NBA Player/);assert.match(html,/Stale prices are hidden/);
});
test('NBA Today and All-sports summary use football projection cards and separate upcoming dates',async()=>{
 // The fall-back Eastern day is 25 hours; 24 hours later can still be today.
 const at='2026-11-01T04:45:00Z';
 class Clock extends Date { constructor(...args){super(...(args.length?args:[at]));} static now(){return Date.parse(at);} }
 const s=load(Clock),api=s.module.exports,today=at,tomorrow='2026-11-02T05:45:00Z';
 const game=(id,kickoff,away,home)=>({id,kickoff,status:'scheduled',teams:{away:{id:'1',name:away,abbreviation:'AWY',logo:'https://a.espncdn.com/a.png'},home:{id:'2',name:home,abbreviation:'HOM'}},projection:{away:110,home:114,total:224,sparse:true}});
 const data={games:[game('NBA-today',today,'Boston Celtics','Detroit Pistons'),game('NBA-tomorrow',tomorrow,'Tomorrow Away','Tomorrow Home')],scheduleFresh:true,readiness:{readyForLiveTrial:true},trial:{note:'NBA picks is open.'}};
 const ctx=api.gamesContext({get:async()=>data});ctx.state.league='NBA';const views=s.KRGames(ctx);views.gamesLive=async()=>'';
 const html=await views.nbaToday(),fold=html.indexOf('<summary>Upcoming NBA');
 assert.ok(html.indexOf('Matchups &amp; projections')<0);assert.ok(html.indexOf('Matchups & projections')<html.indexOf('Player projections vs lines'));
 assert.match(html,/class="proj"/);assert.ok(html.includes('Boston Celtics'));assert.ok(html.includes('a.espncdn.com/a.png'));
 assert.ok(html.indexOf('Tomorrow Away')>fold);assert.ok(!html.slice(0,fold).includes('Tomorrow Away'));
 assert.ok(html.includes('NBA picks · model research'));assert.ok(!html.includes('NBA picks starts Oct. 20'));
 const summary=views.nbaSummary(data);assert.ok(summary.includes('Today’s NBA'));assert.ok(summary.includes('Boston Celtics'));assert.ok(!summary.includes('Tomorrow Away'));
 assert.equal((summary.match(/class="small muted nba-history"/g)||[]).length,1);
 assert.doesNotMatch(summary,/Thin history|class="caution"|Research projection, not a best bet/);
 assert.match(summary,/last season’s team ratings/);
 assert.match(html,/Research projections/);
});
test('projection grid fits its own container instead of forcing viewport columns',()=>{
 const css=fs.readFileSync('site/app.css','utf8');
 assert.match(css,/\.projs \{[^}]*repeat\(auto-fit, minmax\(min\(100%, 320px\), 1fr\)\)/);
 assert.doesNotMatch(css,/@media[^{}]*\{\s*\.projs\s*\{[^}]*repeat\([23],/);
});
test('NBA neutral context does not erase football-specific history or FCS warnings',()=>{
 const s=load(),api=s.module.exports,ctx=api.gamesContext({get:async()=>({})});
 const game={id:'CFB-1',league:'CFB',kickoff:new Date().toISOString(),away:{name:'Away'},home:{name:'Home'},v2:{away:10,home:20,total:30,sparse:true}};
 assert.match(ctx.projCard(game),/Thin history/);
 assert.match(ctx.projCard({...game,fcs:true}),/FBS vs FCS/);
 assert.doesNotMatch(ctx.projCard({...game,league:'NBA'}),/Thin history/);
});
test('NBA Research and Games expose stored projections instead of a football-only dead end',async()=>{
 const s=load(),api=s.module.exports,kickoff=new Date(Date.now()+3600000).toISOString();
 const data={games:[{id:'NBA-1',kickoff,status:'scheduled',teams:{away:{name:'Boston Celtics',abbreviation:'BOS'},home:{name:'Detroit Pistons',abbreviation:'DET'}},projection:{away:110,home:114,total:224}}],scheduleFresh:true};
 const ctx=api.gamesContext({get:async path=>{assert.equal(path,'app/nba.json');return data;}});ctx.state.league='NBA';const views=s.KRGames(ctx);views.gamesLive=async()=>'';
 const games=await views.games({tab:'upcoming'});assert.ok(games.includes('Boston Celtics'));assert.ok(!games.includes('Football only for projections'));
 const research=await views.nbaToday({research:true});assert.ok(research.includes('NBA projections, props &amp; trends'));assert.ok(!research.includes('id="nba-plays"'));
 const source=fs.readFileSync('site/app.js','utf8');
 assert.ok(source.includes("if (state.league === 'NBA') return route.mode === 'players'"));
 assert.ok(source.includes("basketballPlayers({ ...route, league: 'NBA' })"));
 assert.ok(source.includes("(await ensureGames()).nbaToday({ research: true, embedded: true, ...(route.mode === 'trends' ? { mode: 'trends' } : {}) })"));
});
test('NBA posted play leads research, while older results stay in the record fold',async()=>{
 const s=load(),api=s.module.exports,stamp=new Date(Date.now()+86400000).toISOString();
 const play={marketType:'total',direction:'under',line:220.5,odds:-110,book:'DraftKings',kickoff:stamp,teams:{away:{abbreviation:'BOS'},home:{abbreviation:'DET'}},card:'data/cards/trial.png'};
 const data={scheduleFresh:true,trial:{note:'No NBA play has been posted.',plays:[{...play,line:219.5,result:'win',actual:210},play],record:{win:1,loss:0,units:.909,graded:1}}};
 const ctx=api.gamesContext({get:async()=>data});ctx.state.league='NBA';const views=s.KRGames(ctx);views.gamesLive=async()=>'';
 let html=await views.nbaToday();assert.ok(html.indexOf('id="nba-plays"')<html.indexOf('Player projections vs lines'));
 assert.ok(html.indexOf('under 220.5')<html.indexOf('<summary>NBA record'));
 assert.ok(html.indexOf('under 219.5')>html.indexOf('<summary>NBA record'));
 assert.equal((html.match(/id="nba-plays"/g)||[]).length,1);
 data.trial.plays=[{...play,kickoff:new Date(Date.now()-3600000).toISOString()}];html=await views.nbaToday();
 assert.ok(html.indexOf('under 220.5')<html.indexOf('<summary>NBA record'),'live and awaiting-final plays stay above research');
 data.trial.plays=[];html=await views.nbaToday();assert.ok(html.indexOf('No NBA play has been posted.')<html.indexOf('Player projections vs lines'));
 assert.doesNotMatch(html,/BEST BET.*220.5/);
});
test('NBA team trends live in the research trends view; retired research cards stay off NBA Today',async()=>{
 const s=load(),api=s.module.exports;
 const data={scheduleFresh:true,games:[],trends:[],prep:[],trial:{note:'Separate NBA picks'},
  teamTrends:[{window:'LAST SEASON',season:2026,team:{name:'Boston <b>Celtics</b>'},points:119.6,allowed:108.4,games:10,first:'2026-03-01T00:00:00Z',last:'2026-04-01T00:00:00Z'}],
  editorial:[{title:'NBA PROJECTIONS',day:'2026-10-20',card:'data/cards/nba-projections-2026-10-20.png',text:'Boston Celtics <script>bad</script>'}]};
 const ctx=api.gamesContext({get:async()=>data});ctx.state.league='NBA';
 const views=s.KRGames(ctx);views.gamesLive=async()=>'';
 const today=await views.nbaToday();
 for(const gone of ['Team trends','NBA research cards','nba-projections-2026-10-20.png','<script>bad</script>'])assert.ok(!today.includes(gone),gone);
 const trends=await views.nbaToday({research:true,embedded:true,mode:'trends'});
 for(const text of ['Team trends','119.6','108.4','Last 10 recorded games','LAST SEASON'])assert.ok(trends.includes(text),text);
 assert.ok(trends.includes('Boston &lt;b&gt;Celtics&lt;/b&gt;'));assert.ok(!trends.includes('<b>Celtics</b>'));
});
test('NBA prop view shows numeric projection, exact-line samples and holds without fabricated probability',async()=>{
 const s=load(),api=s.module.exports;const stamp=new Date().toISOString(),kickoff=new Date(Date.now()+3600000).toISOString();
 const row={name:'Real <player>',teamName:'Detroit Pistons',kickoff,sourceAt:stamp,statName:'points',line:19.5,over:-110,under:-115,book:'DraftKings',side:'over',gap:4.5,favorite:true,projection:{value:24,minutes:30,season:2026,window:'Last season',sample:10,low:15,high:30},last5:{hits:4,games:5},last10:{hits:8,games:10},seasonHistory:{hits:18,games:25},why:'30 minutes × own rate',caution:'Not opponent-adjusted.'};
 const data={games:[],scheduleFresh:true,trial:{note:'Separate NBA picks'},playerProps:{availabilityAt:stamp,rows:[row,{...row,name:'Held player',projection:null,hold:'Availability: Out'}],holds:[{name:'Held player',reason:'Availability: Out'}]}};
 const ctx=api.gamesContext({get:async()=>data});ctx.state.league='NBA';const views=s.KRGames(ctx);views.gamesLive=async()=>'';
 let html=await views.nbaToday();for(const text of ['Player projections vs lines','Historical baseline: 24','19.5','8/10','18/25','Last season','Availability: Out','FAVORITE PROP','Player availability checked','not a confirmed workload'])assert.ok(html.includes(text),text);
 assert.ok(html.includes('Real &lt;player&gt;'));assert.ok(!html.includes('Real <player>'));
 data.playerProps.rows=[{...row,projection:{...row.projection,value:16,minutes:20,baselineValue:24,baselineMinutes:30,minutesBasis:'analyst-estimate'},roleReview:{headline:'Bench <role>',explanation:'My estimate, not a limit.',checkedAt:stamp,sources:[{url:'https://example.com/news',label:'Current report'}]}}];
 html=await views.nbaToday();for(const text of ['News-aware estimate: 16','20 estimated minutes','Old baseline: 24 at 30','not a coach-announced limit','Bench &lt;role&gt;','Current report'])assert.ok(html.includes(text),text);
 data.playerProps.rows=[{...row,sourceAt:new Date(Date.now()-18000000).toISOString()}];html=await views.nbaToday();assert.ok(!html.includes('Historical baseline: 24'));assert.ok(html.includes('Stale prices are hidden'));
});
test('NBA projection bars use stored model chances and hide unknown, invalid and started estimates',async()=>{
 const s=load(),api=s.module.exports,kickoff=new Date(Date.now()+3600000).toISOString();
 const g={id:'NBA-bar',kickoff,status:'scheduled',teams:{away:{name:'Away',abbreviation:'AWY',color:'#003087'},home:{name:'Home',abbreviation:'HOM',color:'#ce1141'}},projection:{away:110,home:114,total:224,winProb:.73}};
 const data={games:[g],scheduleFresh:true},ctx=api.gamesContext({get:async()=>data});ctx.state.league='NBA';const views=s.KRGames(ctx);views.gamesLive=async()=>'';
 assert.match(await views.games({tab:'upcoming'}),/Kook'n win chance AWY 27%, HOM 73%"><span class="" style="width:27%"><\/span><span class="pick" style="width:73%">/);
 for (const html of [await views.nbaToday(),await views.nbaToday({research:true})]) {
  assert.match(html,/Model win chance: Away 27%, Home 73%/);
  assert.match(html,/width:27\.0%;background:#003087/);assert.match(html,/width:73\.0%;background:#ce1141/);
  assert.match(html,/not injury-adjusted or a bet/);
 }
 g.rosterContext={adjustedMarkets:[],note:'Baseline score model.',holds:['Unknown <rotation>']};
 assert.match(await views.nbaToday(),/Unknown &lt;rotation&gt;/);
 g.rosterContext={adjustedMarkets:['total'],note:'Roster-adjusted total.',holds:[]};
 assert.match(await views.nbaToday(),/not injury-adjusted or a bet/);
 g.rosterContext.adjustedMarkets.push('margin');
 assert.match(await views.nbaToday(),/validated roster adjustment applied; not a bet/);
 delete g.rosterContext;
 for (const chance of [undefined,null,-.1,1.1,NaN,true]) {
  g.projection.winProb=chance;
  assert.doesNotMatch(await views.nbaToday(),/class="pc-bar"/);
 }
 g.projection.winProb=.73;
 for (const status of ['in_progress','final']) {
  g.status=status;assert.doesNotMatch(await views.nbaToday(),/class="pc-bar"/);
 }
 g.status='scheduled';g.kickoff=new Date(Date.now()-3600000).toISOString();
 assert.doesNotMatch(await views.nbaToday(),/class="pc-bar"/);
 g.kickoff=kickoff;g.projection.winProb=.5;
 assert.match(await views.nbaToday(),/Model win chance: Away 50%, Home 50%/);
 const football=ctx.projCard({league:'CFB',away:{name:'Away'},home:{name:'Home'},v2:{away:20,home:24,total:44,winProb:.6}});
 assert.match(football,/Estimated win chance: Away 40%, Home 60%/);
});

test('posted NBA props show the exact player stat and DNP void without a missing team or null final',async()=>{
 const s=load(),api=s.module.exports;
 const play={id:'NBA-prop-test',marketType:'player',player:'Real <Player>',stat:'reb',direction:'under',line:6.5,odds:105,book:'DraftKings',riskUnits:.5,kickoff:new Date(Date.now()+3600000).toISOString(),teams:{home:{abbreviation:'HOM'},away:{abbreviation:'AWY'}},card:'data/cards/prop.png'};
 const data={games:[],trial:{plays:[play],record:{win:0,loss:0,units:0}}};
 const ctx=api.gamesContext({get:async()=>data});ctx.state.league='NBA';const views=s.KRGames(ctx);views.gamesLive=async()=>'';
 let html=await views.nbaToday({data});assert.match(html,/Real &lt;Player&gt; under 6.5 rebounds/);assert.match(html,/0.5u/);assert.doesNotMatch(html,/undefined/);
 play.result='void';play.actual=null;html=await views.nbaToday({data});assert.match(html,/void/);assert.doesNotMatch(html,/final null|final undefined/);
});

test('All-sports Today shows actual posted NBA props before matchup research',()=>{
 const s=load(),views=s.KRGames(s.module.exports.gamesContext());
 const play={id:'NBA-prop-all',marketType:'player',player:'Real Player',stat:'pts',direction:'over',line:20.5,odds:-110,book:'DraftKings',riskUnits:.5,kickoff:new Date().toISOString(),teams:{home:{abbreviation:'HOM'},away:{abbreviation:'AWY'}},card:'data/cards/prop.png'};
 const html=views.nbaSummary({games:[],trial:{plays:[play],record:{win:0,loss:0,units:0}}});
 assert.match(html,/Real Player over 20.5 points/);assert.match(html,/data\/cards\/prop.png/);assert.doesNotMatch(html,/undefined/);
});
test('NBA opportunities retain tracked sample sizes without turning chances into bet probabilities',async()=>{
 const s=load(),api=s.module.exports,stamp=new Date().toISOString(),kickoff=new Date(Date.now()+3600000).toISOString();
 const context={kind:'passing',analysisOnly:true,admissionReady:false,observedAt:stamp,season:{games:7,metrics:{potentialAssists:8}},recent:{games:3,metrics:{potentialAssists:11}},warnings:['Assist definitions/coverage differ']};
 const row={name:'Tracked player',teamName:'Home',kickoff,sourceAt:stamp,statName:'assists',line:4.5,over:-110,under:-110,book:'DraftKings',hold:'Official report not submitted',opportunityContext:[context]};
 const views=s.KRGames(api.gamesContext({get:async()=>({rows:[row]})}));
 const html=await views.nbaToday({data:{games:[],scheduleFresh:true,playerPropsFile:'nba-props.json'},embedded:true,mode:'players'});
 assert.match(html,/11 potential assists per game across 3 recent tracked games/);assert.match(html,/season 8 across 7 tracked games/);
 assert.match(html,/Official report not submitted/);assert.match(html,/not a projection or chance to cash/);assert.match(html,/no conversion rate calculated/);
 assert.doesNotMatch(html,/100%|positive EV|admissionReady/);
});
