'use strict';
const {test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const vm=require('node:vm');
const C=require('../site/core.js'),L=require('../site/live.js'),P=require('../site/personal.js');
function load(Clock=Date){const s={module:{exports:{}},exports:{},KRCore:C,KRLive:L,KRPersonal:P,document:{querySelector:()=>null},localStorage:{getItem:()=>null,setItem:()=>{}},console,URL,URLSearchParams,Intl,Date:Clock,Math,Map,Set,Promise,AbortController,TextEncoder,TextDecoder,setTimeout,clearTimeout,setInterval,clearInterval};s.window=s;s.self=s;s.globalThis=s;vm.runInNewContext(fs.readFileSync('site/app.js','utf8'),s);vm.runInNewContext(fs.readFileSync('site/app-games.js','utf8'),s);const ctx=s.module.exports.gamesContext;s.module.exports.gamesContext=overrides=>ctx({liveFor:()=>null,...overrides});return s;}
test('NBA shares the main Today card, while NHL, MLB and the other scores-only sports never reach an NBA renderer', async () => {
 const source=fs.readFileSync('site/app.js','utf8');
 const today=source.split('VIEWS.today = async')[1].split('\n  };')[0];
 assert.ok(today.indexOf("if (!['ALL', 'NFL', 'CFB', 'NBA', 'CBB'].includes(state.league)) { dropHero(); return sportToday(); }")<today.indexOf('nbaGameRows'),'a scores-only sport leaves before any NBA row is built');
 assert.match(today,/\['ALL', 'NBA'\]\.includes\(state\.league\) \? views\.nbaGameRows\(nba\) : \[\]/);
 assert.doesNotMatch(source.split('const sportToday = async')[1].split('\n  };')[0],/nba/i);
 const asked=[],s=load(),views=s.KRGames(s.module.exports.gamesContext({get:async path=>{asked.push(path);throw Error('none');},maybe:async path=>{asked.push(path);return null;}}));
 for(const id of ['NHL-1','MLB-1','WNBA-1']) assert.match(await views.game({id}),/Game page not available/);
 assert.deepEqual(asked,[],'no basketball file is read for another sport');
});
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
test('a late NBA score feed never shows a past-tip price, a projection or a made-up live score',async()=>{
 const s=load(),api=s.module.exports,kickoff=new Date(Date.now()-1000).toISOString(),stamp=new Date().toISOString();
 const teams={home:{id:'2',name:'Home',abbreviation:'HOM'},away:{id:'1',name:'Away',abbreviation:'AWY'}};
 const g={id:'NBA-9',status:'scheduled',kickoff,teams,scores:{home:0,away:0},projection:{home:114,away:110,total:224},
  spreadQuote:{homeLine:-3.5,home:-110,away:-110,book:'DraftKings',retrievedAt:stamp},totalQuote:{line:220.5,over:-110,under:-110,book:'DraftKings',retrievedAt:stamp},moneylineQuote:{home:-150,away:130,book:'DraftKings',retrievedAt:stamp}};
 const data={games:[g],scheduleFresh:true},views=s.KRGames(api.gamesContext({liveFor:()=>null,get:async path=>path==='app/games/NBA-9.json'?{game:g,players:[]}:data,maybe:async()=>null}));
 const page=()=>views.game({id:g.id}),row=()=>views.nbaGameRows(data).join('')||views.nbaGameRows({games:[{...g,kickoff:stamp}]}).join('');
 for(const html of [await page()]){
  assert.match(html,/Tip time has passed\. The score shows here once it updates\./);
  assert.doesNotMatch(html,/mk-score|live-dot|3\.5|220\.5|−150|\+130|114|110\b|My projected score|No play from me/);
 }
 assert.match(await page(),/href="#games\/live\?sport=NBA">Live scores/);
 assert.match(row(),/^<a class="today-game-row" href="#game\/NBA-9">[\s\S]*<small>Starting<\/small><\/span>/,'no score, no line, and it opens the matchup');
 assert.equal(g.status,'scheduled');assert.equal(g.projection.total,224,'the stored game is not changed');
 g.status='in_progress';g.statusDetail='Q1 8:20';g.scores={home:22,away:20};
 assert.match(row(),/<small><span class="live-dot"><\/span>Live<\/small><b class="num">20–22<\/b>/);
 assert.match(await page(),/Q1 8:20[\s\S]*<b class="mk-score num">20<\/b>[\s\S]*<b class="mk-score num">22<\/b>/);
 g.scores={};assert.doesNotMatch(row(),/–|undefined|null/,'live without a score shows no score');
 g.status='final';g.scores={home:101,away:99};assert.match(row(),/<small>Final<\/small><b class="num">99–101<\/b>/);
});
test('the NBA and college matchup card shows the book\'s spread, total and win price, and drops any price older than four hours',async()=>{
 const s=load(),api=s.module.exports,kickoff=new Date(Date.now()+3600000).toISOString();
 const fresh=()=>new Date(Date.now()-600000).toISOString(),old=new Date(Date.now()-14400000-60000).toISOString();
 const teams={home:{id:'2',name:'Detroit Pistons',shortName:'Pistons',abbreviation:'DET',color:'#1d42ba'},away:{id:'1',name:'Boston Celtics',shortName:'Celtics',abbreviation:'BOS',color:'#008348'}};
 for(const league of ['NBA','CBB']){
  /* The NBA feed and the college feed name the same spread prices differently. */
  const spread=league==='NBA'?{homeLine:3.5,home:-108,away:-112,retrievedAt:fresh()}:{homeLine:3.5,awayLine:-3.5,homeOdds:-108,awayOdds:-112,observedAt:fresh()};
  const g={id:`${league}-5`,kickoff,status:'scheduled',teams,projection:{home:114,away:110,margin:4,total:224},firstTotal:{book:'DraftKings',line:199.5},
   spreadQuote:{...spread,book:'DraftKings'},totalQuote:{line:220.5,over:-105,under:-115,book:'DraftKings',retrievedAt:fresh()},moneylineQuote:{home:140,away:-165,book:'DraftKings',retrievedAt:fresh()}};
  const views=s.KRGames(api.gamesContext({get:async()=>({game:g,players:[]}),maybe:async()=>null}));
  const card=async()=>(await views.game({id:g.id})).split('class="proj big')[1].split('gp-none')[0];
  const cells=html=>[...html.matchAll(/<span class="mk-c">([\s\S]*?)<\/span>/g)].map(m=>m[1].replace('</b><small',' </b><small').replace(/<[^>]+>/g,''));
  let html=await card();
  assert.deepEqual(cells(html),['−3.5 −112','O 220.5 −105','−165','+3.5 −108','U 220.5 −115','+140'],league);
  assert.match(html,/Celtics[\s\S]*Pistons/);
  assert.match(html,/aria-label="Win chance from the odds: Celtics 60%, Pistons 40%"/);
  assert.match(html,/DraftKings · checked 10 min ago/);
  g.moneylineQuote.retrievedAt=old;html=await card();
  assert.deepEqual(cells(html),['−3.5 −112','O 220.5 −105','–','+3.5 −108','U 220.5 −115','–'],'only the old price goes');
  assert.doesNotMatch(html,/Win chance from the odds/);
  delete g.spreadQuote;html=await card();
  assert.deepEqual(cells(html),['–','O 220.5 −105','–','–','U 220.5 −115','–']);
  g.totalQuote.retrievedAt=old;html=await card();
  assert.deepEqual(cells(html),[]);
  assert.match(html,/No book line yet\./);
  assert.doesNotMatch(html,/220\.5|199\.5|checked/,'a first-seen total is history, not a line to bet');
  g.totalQuote.retrievedAt=new Date(Date.now()+600000).toISOString();assert.deepEqual(cells(await card()),[],'nor is a price stamped in the future');
 }
});
test('NBA board shows both books\' numbers, the fair Vegas chance, leans with daylight, OUT rotation players and the first line we saw',async()=>{
 const s=load(),api=s.module.exports,stamp=new Date().toISOString(),kickoff=new Date(Date.now()+3600000).toISOString();
 const g={id:'NBA-1',kickoff,status:'scheduled',teams:{home:{id:'2',name:'Home',abbreviation:'HOM'},away:{id:'1',name:'Away',abbreviation:'AWY'}},projection:{home:115,away:110,total:224,margin:5,winProb:.64},
  spreadQuote:{homeLine:-3.5,awayLine:3.5,home:-110,away:-110,book:'DraftKings',retrievedAt:stamp},totalQuote:{line:220.5,over:-115,under:-105,book:'DraftKings',retrievedAt:stamp},moneylineQuote:{home:-150,away:130,book:'DraftKings',retrievedAt:stamp},
  firstQuote:{book:'DraftKings',retrievedAt:'2026-11-30T21:00:00Z',homeLine:-2.5,total:222.5},out:{'2':[{name:'Bench Player',status:'Out',minutes:18}]}};
 const ctx=api.gamesContext({get:async()=>({games:[g],modelCheck:{basis:'replayed',seasons:[2025,2026],side:[1138,1193],total:[1209,1220],winner:[1776,865],upset:[160,197]}})});ctx.state.league='NBA';const views=s.KRGames(ctx);
 let html=(await views.games({tab:'upcoming'})).replace(/&#39;/g,"'");
 for(const word of ['<b>HOM -3.5</b>',"Kook'n HOM -5.0",'Lean HOM -3.5','<b>220.5</b>','Lean Over','<small>To win</small><b>HOM -150</b><span>AWY +130</span><em class="gb-lean">Pick HOM</em>','Kook\'n: <b>HOM 64%</b>','Vegas: <b>HOM 58%</b>','Bench Player <span class="gb-move">18 min</span>','spread HOM -2.5 → HOM -3.5 · total 222.5 → 220.5','<small>Winner picks</small><b>67%</b><i>1,776–865</i>','<small>Upset alerts</small><b>45%</b>','replayed over the 2025–26 seasons'])assert.ok(html.includes(word),word);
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
test('an NBA game page marks the prop I posted, shows both prices, and drops old prices', async () => {
 const s=load(), api=s.module.exports;
 const kickoff=new Date(Date.now()+3600000).toISOString(), sourceAt=new Date().toISOString();
 const game={id:'NBA-1',providerId:'1',status:'scheduled',kickoff,
   teams:{away:{id:'1',name:'Away',abbreviation:'AWY'},home:{id:'2',name:'Home',abbreviation:'HOM'}}};
 const play={id:'mine',athleteId:'11',player:'Example <Player>',market:'pts',line:15.5,direction:'under',odds:-104,book:'FanDuel',riskUnits:1,kickoff,league:'NBA',gameId:'NBA-1',gameIds:['NBA-1'],status:'active',posted:true,title:'Example under 15.5 points'};
 const row={athleteId:'11',stat:'pts',line:15.5,book:'FanDuel',eventId:'1',team:'1',name:'Example <Player>',sourceAt,over:-118,under:-102,favorite:true,side:'over',projection:{value:21.4}};
 const props={rows:[]};
 const ctx=api.gamesContext({get:async path=>path==='app/games/NBA-1.json'?{game,generatedAt:sourceAt,players:[],picks:[],matchupPropEvents:['1']}:{...props,generatedAt:sourceAt},
   maybe:async path=>path==='app/today.json'?{games:[],picks:[play]}:null});
 const views=s.KRGames(ctx);
 const page=async(...rows)=>{props.rows=rows;return views.game({id:game.id});};
 const lines=html=>(html.match(/<a class="pr-line[\s\S]*?<\/a>/g)||[]);
 const dk={...row,book:'DraftKings',line:16.5,over:-110,under:-120};
 const html=await page(dk,row);
 assert.match(html,/My play in this game/);
 assert.equal(lines(html).length,1,'one quote a stat');
 const [mine]=lines(html);
 assert.match(mine,/<a class="pr-line is-mine" href="#player\/NBA\/11\?stat=pts&amp;line=15\.5&amp;direction=under&amp;book=FanDuel&amp;game=NBA-1">/,'the book and line I posted, on the side I posted');
 assert.match(mine,/<b class="num">15\.5<\/b> points<\/span><span class="pr-o num">O −118 · U −102<\/span>/);
 assert.match(mine,/<span class="pr-mine">My play: under 15\.5 at -104<\/span>/);
 assert.match(html,/Example &lt;Player&gt;/);assert.doesNotMatch(html,/Example <Player>|21\.4|FAVORITE|Official pick|lean-tag/);
 const moved=lines(await page(dk))[0];
 assert.match(moved,/<b class="num">16\.5<\/b> points<\/span><span class="pr-o num">O −110 · U −120<\/span>[\s\S]*My play: under 15\.5 at -104/,'a moved line keeps its own prices, and my play keeps its own number');
 const stale=await page({...row,sourceAt:new Date(Date.now()-5*3600000).toISOString()});
 assert.match(lines(stale)[0],/<b class="num">15\.5<\/b> points<\/span><span class="pr-o num">No price<\/span>/);
 assert.doesNotMatch(stale,/Prices checked|−118|−102/);
 for(const change of [{posted:false},{status:'withdrawn'},{gameId:'NBA-2',gameIds:['NBA-2']},{athleteId:'12'},{market:'reb'}]){
   const kept={...play};Object.assign(play,change);
   assert.doesNotMatch(await page(row),/is-mine|pr-mine/,JSON.stringify(change));
   Object.assign(play,kept);
 }
 game.status='in_progress';game.kickoff=new Date(Date.now()-600000).toISOString();
 assert.match(await page(row),/The lines from before tip[\s\S]*These are not live prices\.[\s\S]*<span class="pr-o num">No price<\/span>/);
});

test('basketball prop boxes are the stored last games, newest on the right, with combos added up game by game', async () => {
 const s=load(), api=s.module.exports, kickoff=new Date(Date.now()+3600000).toISOString(), sourceAt=new Date().toISOString();
 const game={id:'NBA-1',providerId:'1',status:'scheduled',kickoff,teams:{away:{id:'1',name:'Away'},home:{id:'2',name:'Home'}}};
 const base={athleteId:'11',eventId:'1',team:'1',name:'Guard',sourceAt,over:-110,under:-110,book:'DraftKings',last5:{hits:5,games:5}};
 const rows=[{...base,stat:'pts',line:14.5},{...base,stat:'pa',line:20.5},{...base,stat:'fg3m',line:.5},{...base,athleteId:'12',name:'New Guard',stat:'pts',line:9.5}];
 const recentValues={'11':{pts:[30,12,14,15,0,22],reb:[1,1,1,1,1,1],ast:[9,8,7,6,5,4],fg3m:[1,0,0,2,0,0],min:[36,30,30,30,30,32]}};
 const views=s.KRGames(api.gamesContext({get:async path=>path==='app/games/NBA-1.json'?{game,generatedAt:sourceAt,players:[['11','Guard','G','1','AWY']],recentValues,matchupPropEvents:['1']}:{rows,generatedAt:sourceAt},maybe:async()=>null}));
 const html=await views.game({id:game.id}),line=word=>html.match(/<a class="pr-line[\s\S]*?<\/a>/g).find(a=>a.includes(`</b> ${word}</span>`));
 assert.match(line('points'),/aria-label="Last 5 games: 12, 14, 15, 0, 22"><i class="num">12<\/i><i class="num">14<\/i><i class="num hit">15<\/i><i class="num">0<\/i><i class="num hit">22<\/i><\/span><span class="pr-h">Over in 3 of 6</);
 assert.match(line('points + assists'),/aria-label="Last 5 games: 20, 21, 21, 5, 26"/,'each combo game adds the same night');
 assert.match(line('threes'),/<i class="num">0<\/i><i class="num">0<\/i><i class="num hit">2<\/i><i class="num">0<\/i><i class="num">0<\/i>/);
 assert.match(html,/30 minutes a game lately/,'the last five games, not the sixth');
 const fresh=html.slice(html.indexOf('New Guard'));
 assert.match(fresh,/aria-label="Last 0 games: none"><\/span><span class="pr-h">No games yet</);
});

test('NBA matchup loads its own current prop file, with a full board fallback when needed', async () => {
  const s=load(), api=s.module.exports, seen=[];
  const kickoff=new Date(Date.now()+3600000).toISOString(), generatedAt=new Date().toISOString();
  const teams={away:{id:'1',name:'Away'},home:{id:'2',name:'Home'}};
  const games=[{id:'NBA-1',kickoff,teams},{id:'NBA-2',kickoff,teams}];
  const row={eventId:'1',athleteId:'11',team:'1',name:'Exact Player',stat:'pts',line:15.5,
    book:'DraftKings',over:-110,under:-110,sourceAt:generatedAt};
  const columns=Object.keys(row);
  let shard={generatedAt,columns,values:[columns.map(key=>row[key])]}, local=true;
  const views=s.KRGames(api.gamesContext({get:async path=>{
    if (path.startsWith('app/games/')) {
      if (!local) throw Error('missing');
      return {game:games.find(game => path === `app/games/${game.id}.json`), generatedAt, players:[], picks:[], matchupPropEvents:path.includes('NBA-1')?['1']:[]};
    }
    seen.push(path);
    return path==='app/nba-props/1.json' ? shard : {rows:[row,{...row,eventId:'2',name:'Other Game Player'},{...row,athleteId:'12',team:'99',name:'Traded Player'}]};
  },maybe:async path=>path==='sports.json'?{leagues:{NBA:{games}}}:null}));
  const page=await views.game({id:'NBA-1'});
  assert.match(page,/Exact Player[\s\S]*#player\/NBA\/11\?stat=pts&amp;line=15\.5&amp;direction=over&amp;book=DraftKings&amp;game=NBA-1/);
  assert.deepEqual(seen.splice(0),['app/nba-props/1.json']);
  assert.doesNotMatch(await views.game({id:'NBA-2'}),/Exact Player|Player props/);
  assert.deepEqual(seen,[],'a game with no stored props asks for none');
  for (const bad of [{generatedAt,columns,values:[['incomplete']]},{generatedAt:'stale',rows:[{...row,name:'Old File Player'}]}]) {
    shard=bad;
    assert.equal(await views.game({id:'NBA-1'}),page,'only this game, and only players on these two teams');
    assert.deepEqual(seen.splice(0),['app/nba-props/1.json','app/nba-props.json']);
  }
  local=false;
  const plain=await views.game({id:'NBA-1'});
  assert.match(plain,/Away at Home/,'a game without its own file still opens from the schedule');
  assert.doesNotMatch(plain,/Exact Player|Player props/);
  assert.match(await views.game({id:'NBA-77'}),/Matchup unavailable/);
});

test('an NBA player the league lists as out stays on the page with his status, and our own unfinished checks are not a status', async () => {
 const s=load(), api=s.module.exports;
 const kickoff=new Date(Date.now()+3600000).toISOString(), sourceAt=new Date().toISOString();
 const game={id:'NBA-1',kickoff,teams:{away:{id:'1',name:'Away'},home:{id:'2',name:'Home'}},out:{'1':[{name:'Star <Forward>',status:'Out',minutes:34.4}],'2':[]}};
 const row={eventId:'1',athleteId:'11',team:'1',name:'Held Player',stat:'pts',line:18.5,book:'DraftKings',over:-110,under:-110,sourceAt,hold:'Availability: Unavailable',projection:null};
 const rows=[row,{...row,stat:'reb',line:4.5,hold:null},{...row,athleteId:'12',name:'Ready Player',hold:'Availability: Available'},{...row,athleteId:'13',name:'Unchecked Player',hold:'Official report not submitted'}];
 const views=s.KRGames(api.gamesContext({get:async path=>path==='app/games/NBA-1.json'?{game,players:[['11','Held Player','G','1','AWY']]}:{rows},maybe:async()=>null}));
 const html=await views.game({id:game.id}),card=name=>html.match(/<article class="pr">[\s\S]*?<\/article>/g).find(a=>a.includes(name));
 assert.match(card('Held Player'),/<span class="badge warn">Unavailable<\/span>/);
 assert.equal((card('Held Player').match(/class="pr-line"/g)||[]).length,2,'the status covers every market he has');
 assert.match(card('Held Player'),/#player\/NBA\/11\?stat=pts&amp;line=18\.5&amp;direction=over/);
 for(const name of ['Ready Player','Unchecked Player']) assert.doesNotMatch(card(name),/badge|Available|not submitted/,name);
 assert.match(html,/Who’s out[\s\S]*<span class="badge warn">Out<\/span><b>Star &lt;Forward&gt;<\/b> <span class="muted">34 minutes a game<\/span>/);
});

test('with no player prices yet, the page lists who has been playing and their last five games', async () => {
 const s=load(), api=s.module.exports, kickoff=new Date(Date.now()+3600000).toISOString();
 const recentValues={'11':{pts:[40,10,12,0,8,20],reb:[9,2,2,2,2,2],ast:[0,0,0,0,0,0],fg3m:[0,0,0,0,0,0],min:[40,20,22,24,26,28]},
  '12':{pts:[2,4],reb:[1,1],ast:[0,1],fg3m:[0,0],min:[6,8]}, '14':{pts:[5],reb:[3],ast:[1],fg3m:[0],min:[31]}};
 const players=[['11','Recent <Guard>','G','1'],['12','Deep Bench','G','1'],['13','No Games Yet','G','1'],['14','Other Team','F','99']];
 for(const league of ['NBA','CBB']){
  const game={id:`${league}-1`,kickoff,teams:{away:{id:'1',name:'Away'},home:{id:'2',name:'Home'}}};
  const views=s.KRGames(api.gamesContext({get:async path=>path===`app/games/${league}-1.json`?{game,players,recentValues}:{rows:[]},maybe:async()=>null}));
  const html=await views.game({id:game.id}),table=html.split('Who plays')[1].split('</section>')[0];
  assert.match(table,new RegExp(`<a href="#player/${league}/11">Recent &lt;Guard&gt;</a></td><td class="n">24</td><td class="n">10\\.0</td><td class="n">2\\.0</td><td class="n">0\\.0</td>`),'last five games only, zeros counted');
  assert.equal((table.match(/<tr><td>/g)||[]).length,1);
  assert.doesNotMatch(html,/Deep Bench|No Games Yet|Other Team|pr-line|No price/,'no line is made up');
 }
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
test('projection grid fits its own container instead of forcing viewport columns',()=>{
 const css=fs.readFileSync('site/app.css','utf8');
 assert.match(css,/\.projs \{[^}]*repeat\(auto-fit, minmax\(min\(100%, 320px\), 1fr\)\)/);
 assert.doesNotMatch(css,/@media[^{}]*\{\s*\.projs\s*\{[^}]*repeat\([23],/);
});

test('the NBA win bar comes from the book\'s two prices, never from my formula, and goes when the prices do',async()=>{
 const s=load(),api=s.module.exports,kickoff=new Date(Date.now()+3600000).toISOString(),retrievedAt=new Date().toISOString();
 const g={id:'NBA-8',kickoff,status:'scheduled',teams:{away:{id:'1',name:'Away',abbreviation:'AWY',color:'#003087'},home:{id:'2',name:'Home',abbreviation:'HOM',color:'#ce1141'}},projection:{away:110,home:114,total:224,winProb:.73},
  moneylineQuote:{home:-150,away:130,book:'DraftKings',retrievedAt}};
 const data={games:[g],scheduleFresh:true},ctx=api.gamesContext({get:async path=>path==='app/games/NBA-8.json'?{game:g,players:[]}:data,maybe:async()=>null});ctx.state.league='NBA';const views=s.KRGames(ctx);views.gamesLive=async()=>'';
 assert.match(await views.games({tab:'upcoming'}),/Kook'n win chance AWY 27%, HOM 73%"><span class="" style="width:27%"><\/span><span class="pick" style="width:73%">/,'the Games board still grades my own number');
 const page=()=>views.game({id:g.id});
 const html=await page();
 assert.match(html,/aria-label="Win chance from the odds: Away 42%, Home 58%"><span style="width:42%;background:#003087;[^"]*">42%<\/span><span style="width:58%;background:#ce1141;/);
 assert.doesNotMatch(html,/73%|27%/);
 for(const quote of [null,{home:-150,away:null},{home:0,away:130},{home:-150,away:NaN},{home:true,away:130}]){
  g.moneylineQuote=quote&&{...quote,book:'DraftKings',retrievedAt};
  assert.doesNotMatch(await page(),/class="pc-bar"/,JSON.stringify(quote));
 }
 g.moneylineQuote={home:-150,away:130,book:'DraftKings',retrievedAt};
 for (const status of ['in_progress','final']) { g.status=status;assert.doesNotMatch(await page(),/class="pc-bar"/,status); }
 g.status='scheduled';g.kickoff=new Date(Date.now()-3600000).toISOString();
 assert.doesNotMatch(await page(),/class="pc-bar"/,'nor after tip time');
});
test('NBA research opens on the player board, and its trends are recorded team scoring only',async()=>{
 const source=fs.readFileSync('site/app.js','utf8'),games=fs.readFileSync('site/app-games.js','utf8');
 const route=source.split("if (state.league === 'NBA') return route.mode === 'milestones'")[1].split("if (state.league === 'CBB'")[0];
 assert.match(route,/route\.mode === 'trends' \? [^\n]*nbaTrends\(\)/);
 assert.match(route,/basketballPlayers\(\{ \.\.\.route, mode: 'players', league: 'NBA' \}\)/,'every other NBA research link lands on the player board');
 for(const gone of ['Historical baseline','FAVORITE PROP','my number is','Player projections vs lines','NBA games & projections']) assert.ok(!games.includes(gone),gone);
 const s=load(),api=s.module.exports,kickoff=new Date(Date.now()+3600000).toISOString();
 const trend=(id,name,points)=>({window:'LAST 10',season:2027,team:{id,name},points,allowed:108.4,games:10,first:'2026-11-01T00:00:00Z',last:'2026-11-28T00:00:00Z'});
 const data={games:[{id:'NBA-1',kickoff,teams:{home:{id:'2'},away:{id:'7'}}}],teamTrends:[trend('2','Boston <b>Celtics</b>',119.6),trend('9','Not Tonight',101.5)]};
 const html=await s.KRGames(api.gamesContext({get:async()=>data})).nbaTrends();
 for(const text of ['Team scoring','119.6 scored','108.4 allowed','Last 10 recorded games','Boston &lt;b&gt;Celtics&lt;/b&gt;']) assert.ok(html.includes(text),text);
 assert.doesNotMatch(html,/Not Tonight|<b>Celtics|undefined|NaN/);
 data.games=[];data.teamTrends=[];
 assert.match(await s.KRGames(api.gamesContext({get:async()=>data})).nbaTrends(),/once the next slate is set/);
});
