'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const C=require('../site/core.js'),L=require('../site/live.js'),P=require('../site/personal.js');
function views(get){const s={module:{exports:{}},exports:{},KRCore:C,KRLive:L,KRPersonal:P,document:{querySelector:()=>null},localStorage:{getItem:()=>null,setItem:()=>{}},console,URL,URLSearchParams,Intl,Date,Math,Map,Set,Promise,AbortController,TextEncoder,TextDecoder,setTimeout,clearTimeout,setInterval,clearInterval};s.window=s;s.self=s;s.globalThis=s;vm.runInNewContext(fs.readFileSync('site/app.js','utf8'),s);vm.runInNewContext(fs.readFileSync('site/app-games.js','utf8'),s);return s.KRGames(s.module.exports.gamesContext({get,liveFor:()=>null,maybe:path=>get(path).catch(()=>null)}));}
test('a college game page keeps last season, an old total and an unplayed record out of tonight\'s numbers',async()=>{
 const g={id:'CBB-1',date:'2099-11-02',kickoff:'2099-11-02T23:00Z',teams:{home:{id:'1',name:'Home'},away:{id:'2',name:'Away'}},projection:{home:72,away:68,total:140,winProb:.62,neutral:true,sparse:true},
  stats:{home:{current:{season:2027,games:0,wins:0,losses:0,ppg:0,allowed:0},prior:{season:2026,games:30,wins:20,losses:10,ppg:80,allowed:70}},away:{current:{season:2027,games:3,wins:2,losses:1,ppg:77.3,allowed:0}}},firstTotal:{line:145.5,book:'DraftKings',capturedAt:'2026-11-01T15:00Z'}};
 const v=views(async path=>path==='app/cbb.json'?{scheduleFresh:true,note:'Research, not picks.',games:[g],sheets:[{file:'cbb-sheet-2099-11-02-1.svg',date:g.date,page:1,pages:1}]}:{game:g,players:[]});
 const slate=await v.cbbToday();
 assert.match(slate,/today-game-list[\s\S]*Projection sheets[\s\S]*Sheet 1\/1/);
 assert.doesNotMatch(slate,/145\.5|pc-bar/);
 const html=await v.game({id:g.id});
 assert.match(html,/College · neutral site/);
 assert.match(html,/This season[\s\S]*Away<\/p><p><b>2–1<\/b> · scores 77\.3, gives up 0 a game/);
 assert.doesNotMatch(html,/0–0|20–10|scores 80|scores 0,/,'a team with no games yet has no record line');
 assert.match(html,/No book line yet\./);
 assert.doesNotMatch(html,/145\.5|pc-bar|62%|Best Bet|positive EV/);
});
test('a college game without a book line shows no line, and my number only in the closed fold', async () => {
 const teams={home:{id:'1',name:'Butler',abbreviation:'BTLR'},away:{id:'2',name:'Pitt',abbreviation:'PITT'}};
 const game={id:'CBB-1',kickoff:'2099-11-02T23:00Z',teams,projection:{home:82.5,away:75.5,total:157.9,margin:7.1},
   firstTotal:{line:157.5,book:'DraftKings',capturedAt:'2026-11-12T23:00Z'}};
 const v=views(async path=>path==='app/cbb.json'?{games:[game],scheduleFresh:true}:{game,players:[]});
 for (const [margin, expected] of [[7.1,'BTLR -7.1'],[-3.2,'PITT -3.2'],[0,'Even']]) {
   game.projection.margin=margin;
   const slate=await v.cbbToday();
   assert.match(slate,/<a class="today-game-row" href="#game\/CBB-1">[\s\S]*Pitt[\s\S]*Butler/);
   assert.doesNotMatch(slate,/7\.1|3\.2|O\/U|157/,'the list never fills a missing line with my number');
   const [card,fold]=(await v.game({id:game.id})).split('<summary>My projected score');
   assert.match(card,/No book line yet\./);
   assert.doesNotMatch(card,/7\.1|3\.2|157\.9|mk-c/);
   assert.ok(fold.includes(`<td>Spread</td><td class="n">${expected}</td><td class="n">–</td>`),expected);
   assert.match(fold, /<td>Total<\/td><td class="n">157\.9<\/td><td class="n">–<\/td>/,'an old total is not the book\'s line');
 }
});

test('a fresh college spread keeps its side and both prices, and an old or future one is not a line', async () => {
 const now = Date.now();
 const game = {id:'CBB-1', kickoff:new Date(now + 3600000).toISOString(),
   teams:{home:{id:'1',name:'Butler',abbreviation:'BTLR'},away:{id:'2',name:'Pitt',abbreviation:'PITT'}},
   projection:{home:82.5,away:75.5,total:157.9,margin:7.0},
   spreadQuote:{homeLine:-3.5,awayLine:3.5,homeOdds:-108,awayOdds:-112,book:'DraftKings',
     observedAt:new Date(now - 60000).toISOString()}};
 const v=views(async path=>path==='app/cbb.json'?{games:[game],scheduleFresh:true}:{game,players:[]});
 assert.match(await v.cbbToday(), /<b class="num">BTLR −3\.5<\/b>/);
 const html=await v.game({id:game.id});
 assert.match(html, /<b class="num">\+3\.5<\/b><small class="num">−112<\/small>[\s\S]*Butler[\s\S]*<b class="num">−3\.5<\/b><small class="num">−108<\/small>/);
 assert.match(html, /DraftKings · checked/);
 assert.match(html, /<td>Spread<\/td><td class="n">BTLR -7\.0<\/td><td class="n">BTLR -3\.5<\/td>/);
 game.spreadQuote={...game.spreadQuote,homeLine:3.5,awayLine:-3.5};
 assert.match(await v.cbbToday(), /<b class="num">PITT −3\.5<\/b>/,'the favorite is named, whoever is home');
 for (const observedAt of [now - 14460000, now + 60000]) {
   game.spreadQuote.observedAt = new Date(observedAt).toISOString();
   const page = await v.game({id:game.id});
   assert.match(page, /No book line yet\./);
   assert.doesNotMatch(page, /3\.5|DraftKings/);
   assert.doesNotMatch(await v.cbbToday(), /3\.5/);
 }
});

test('CBB Today previews six matchups and Games keeps the complete slate', async () => {
 const kickoff = '2099-11-02T23:00:00Z';
 const games = Array.from({length: 9}, (_, i) => ({id: `CBB-${i+1}`, kickoff,
   teams:{home:{name: `Home ${i}`}, away:{name: `Away ${i}`}}}));
 const v = views(async () => ({games, scheduleFresh:true}));
 const today = await v.cbbToday({preview:true});
 assert.equal((today.match(/class="today-game-row"/g) || []).length, 6);
 assert.match(today, /#games\/upcoming\?sport=CBB">View all 9 matchups/);
 assert.match(today, /Compare spreads[\s\S]*Player charts[\s\S]*class="today-game-row"/);
 assert.doesNotMatch(today, /#game\/CBB-9/);
 const complete = await v.cbbToday({gamesPage:true});
 assert.equal((complete.match(/class="today-game-row"/g) || []).length, 9);
 assert.match(complete, /#game\/CBB-9/);
});
test('CBB research handles missing payload instead of football fallback',async()=>{const html=await views(async()=>{throw Error('offline');}).cbbToday();assert.match(html,/CBB research could not be loaded/);assert.doesNotMatch(html,/NFL/);});

test('a college game with only a projected score never shows a made-up win chance',async()=>{
 const g={id:'CBB-9',kickoff:'2099-11-02T23:00Z',teams:{home:{id:'1',name:'Home'},away:{id:'2',name:'Away'}},projection:{home:72,away:68,neutral:false},stats:{}};
 const html=await views(async path=>path==='app/today.json'?{games:[],picks:[]}:{game:g}).game({id:g.id});
 assert.doesNotMatch(html,/class="pc-bar"|NaN|undefined|null|Win chance|>Total</);
 assert.match(html.split('<summary>My projected score')[1],/Away 68, Home 72[\s\S]*Home -4\.0/,'the spread comes from the score, and a missing total has no row');
});

test('CBB posted picks retain exact terms, result and source separation',async()=>{
 const p={id:'CBB-pick',publishedAt:'2026-11-03T15:00Z',kickoff:'2026-11-03T23:00Z',marketType:'spread',direction:'away',line:10.5,odds:-118,book:'DraftKings',reason:'Current rotation case.',countercase:'Frontcourt mismatch.',game:{teams:{away:{name:'Away',abbreviation:'AWY'},home:{name:'Home',abbreviation:'HOM'}}},result:'loss',actual:-12};
 const html=views(async()=>({})).cbbPicks({picks:{plays:[p],win:0,loss:1,units:-1,note:'Separate from model research.'}});
 for(const text of ['AWY +10.5','-118','LOSS','-1.00u','Current rotation case.','Frontcourt mismatch.','Separate from model research.','AWY scoring margin: -12'])assert.ok(html.includes(text),text);
 assert.doesNotMatch(html,/positive EV|fair odds|guarantee/);
});

test('basketball cards open matchup details and NBA props stay in their own game', async () => {
  const kickoff = '2099-11-02T23:00Z';
  const teams = {home:{id:'1',name:'Home',abbreviation:'HOM'},away:{id:'2',name:'Away',abbreviation:'AWY'}};
  const cbb = {id:'CBB-1',kickoff,teams,projection:{home:72,away:68,total:140}};
  const nba = {id:'NBA-2',providerId:'2',kickoff,teams,status:'scheduled',projection:{home:112,away:108,total:220}};
  const prop = {eventId:'2',athleteId:'42',team:'1',teamName:'Home',name:'Matched player',kickoff,stat:'pts',statName:'Points',line:15.5,over:-110,under:-114,book:'FanDuel',side:'over',sourceAt:new Date().toISOString(),projection:{value:17.2,low:11,high:23}};
  const v = views(async path => {
    if (path === 'app/cbb.json') return {games:[cbb],scheduleFresh:true};
    if (path === 'app/games/CBB-1.json') return {game:cbb,players:[['43','College player','G','2','AWY','2099-10-31',5]],recentValues:{'43':{pts:[14,16],reb:[5,5],ast:[3,3],fg3m:[1,1],min:[28,31]}}};
    if (path === 'app/games/NBA-2.json') return {game:nba,players:[['42','Matched player','G','1','HOM','2099-10-31',5]]};
    if (path === 'app/nba-props.json') return {rows:[prop,{...prop,eventId:'3',name:'Other game player'}]};
    throw Error(path);
  });
  assert.match(await v.cbbToday(), /href="#game\/CBB-1"/);
  const college = await v.game({id:'CBB-1'});
  assert.match(college, /<h1>Away at Home<\/h1>/);
  assert.match(college, /<a href="#player\/CBB\/43">College player<\/a><\/td><td class="n">30<\/td><td class="n">15\.0<\/td>/);
  assert.doesNotMatch(college, /Matched player|pr-line|No price/, 'college has no player prices, so none are shown');
  const matchup = await v.game({id:'NBA-2'});
  assert.match(matchup, /Matched player[\s\S]*<b class="num">15\.5<\/b> points<\/span><span class="pr-o num">O −110 · U −114<\/span>/);
  assert.match(matchup, /#player\/NBA\/42\?stat=pts&amp;line=15\.5&amp;direction=over&amp;book=FanDuel&amp;game=NBA-2/);
  assert.doesNotMatch(matchup, /Other game player|Kook’n range|Projection gap/);
  assert.match(matchup, /<p class="pr-note"><b>My number: 17\.2 points<\/b> · Model leans over \(1\.7 above the line\)<\/p>/, 'no minutes stored, so no why');
});

test('an NBA prop row is one book\'s whole quote, DraftKings first, and team ids decide who is on the page', async () => {
  const kickoff = new Date(Date.now()+3600000).toISOString(), sourceAt = new Date().toISOString();
  const nba = {id:'NBA-2',providerId:'2',kickoff,status:'scheduled',teams:{
    home:{id:'1',name:'Home',abbreviation:'HOM'},away:{id:'2',name:'Away',abbreviation:'AWY'}}};
  const quote = {eventId:'2',athleteId:'42',team:'1',name:'Matched player',kickoff,sourceAt,stat:'pts',
    line:15.5,book:'FanDuel',over:-110,under:-112,side:'over',projection:{value:17.2}};
  const rows = [quote,{...quote,line:17.5,book:'DraftKings',over:105,under:-135},{...quote,stat:'reb',line:6.5,over:null},
    {...quote,athleteId:'43',team:'999',teamName:'Home',name:'Wrong roster'}];
  const v = views(async path => {
    if (path === 'app/games/NBA-2.json') return {game:nba,generatedAt:'same',matchupPropEvents:['2'],players:[]};
    if (path === 'app/nba-props/2.json') return {rows,generatedAt:'same'};
    throw Error(path);
  });
  const page = await v.game({id:nba.id});
  const lines = page.match(/<a class="pr-line[\s\S]*?<\/a>/g);
  assert.equal(lines.length, 2);
  assert.match(lines[0], /line=17\.5&amp;direction=over&amp;book=DraftKings&amp;game=NBA-2"[\s\S]*17\.5<\/b> points<\/span><span class="pr-o num">O \+105 · U −135</);
  assert.match(lines[1], /line=6\.5&amp;direction=over&amp;book=FanDuel[\s\S]*6\.5<\/b> rebounds<\/span><span class="pr-o num">U −112</, 'a missing over price is left off');
  assert.doesNotMatch(page, /Wrong roster|line=15\.5/);
});
test('a basketball game page keeps the final score and players after tip, and never a 0–0 while the feed is late', async () => {
  const kickoff = new Date(Date.now() - 4 * 3600000).toISOString();
  const teams = {home:{id:'1',name:'Home',abbreviation:'HOM'},away:{id:'2',name:'Away',abbreviation:'AWY'}};
  const game = {id:'CBB-3',providerId:'3',status:'final',kickoff,teams,scores:{home:82,away:74},projection:{home:70,away:75,total:145}};
  const heldGame = {id:'CBB-4',status:'scheduled',kickoff,teams,scores:{home:0,away:0}};
  const v = views(async path => {
    if (path === 'app/games/CBB-3.json') return {game,players:[['43','College player','G','2','AWY']],recentValues:{'43':{pts:[13,15],reb:[1,1],ast:[1,1],fg3m:[1,1],min:[30,30]}}};
    if (path === 'sports.json') return {leagues:{CBB:{games:[game,heldGame]}}};
    throw Error(path);
  });
  const final = await v.game({id:game.id});
  assert.match(final, /<h1>Away at Home<\/h1>/);
  assert.match(final, /Final · [\s\S]*<span class="mk-team is-down">[\s\S]*<b class="mk-score num">74<\/b>[\s\S]*<b class="mk-score num">82<\/b>/);
  assert.match(final, /href="#player\/CBB\/43">College player/);
  assert.doesNotMatch(final, /Matchup unavailable|No play from me|My projected score|No book line yet/);
  const waiting = await v.game({id:heldGame.id});
  assert.match(waiting, /Away at Home[\s\S]*Tip time has passed\. The score shows here once it updates\./);
  assert.doesNotMatch(waiting, /mk-score|Final/);
  assert.match(await v.game({id:'CBB-99'}), /Matchup unavailable/);
});

test('a published pregame projection stays visible for a started matchup in either basketball league', async () => {
  const tip = Date.now() - 3600000;
  for (const league of ['NBA', 'CBB']) {
    const game = {id: league + '-2', kickoff: new Date(tip).toISOString(), status: 'in_progress',
      teams: {home: {id: '1', name: 'Home'}, away: {id: '2', name: 'Away'}}, scores: {home: 40, away: 39},
      projection: {home: 82, away: 76, total: 158, margin: 6, winProb: .64}};
    const detail = {game, generatedAt: new Date(tip - 1000).toISOString(), players: []};
    const page = views(async () => detail);
    const html = await page.game({id: game.id});
    assert.match(html, /Pregame projection[\s\S]*Away 76, Home 82[\s\S]*Home -6\.0[\s\S]*158\.0/);
    assert.match(html, /Home 64%/);
    detail.generatedAt = new Date(tip + 1000).toISOString();
    assert.doesNotMatch(await page.game({id: game.id}), /Away 76, Home 82/);
    game.projectedAt = new Date(tip - 1000).toISOString();
    assert.match(await page.game({id: game.id}), /Away 76, Home 82/);
  }
});

test('basketball matchup header keeps both rounded pregame scores through tip and final', async () => {
  for (const league of ['NBA', 'CBB']) {
    for (const status of ['scheduled', 'in_progress', 'final']) {
      const tip = Date.now() + (status === 'scheduled' ? 1 : -1) * 3600000;
      const game = {id: league + '-2', kickoff: new Date(tip).toISOString(), status,
        teams: {away: {id:'1', abbreviation:'NY'}, home: {id:'2', abbreviation:'CHA'}},
        scores: {away:21, home:19}, projection: {away:106.5, home:100.2}};
      const detail = {game, generatedAt: new Date(tip - 7200000).toISOString()};
      const page = views(async () => detail);
      const header = (await page.game({id:game.id})).split('class="proj big')[1].split('class="pc-meta"')[0];
      assert.match(header, /Pregame projected score[\s\S]*NY[\s\S]*>107<[\s\S]*CHA[\s\S]*>100</);
      assert.doesNotMatch(header, /<details/);
      game.hold = 'Unavailable';
      assert.doesNotMatch((await page.game({id:game.id})).split('class="pc-meta"')[0], />107</);
    }
  }
});

test('an NBA line shows my number and its why in plain words, never beside my play, a ticket leg or an Out player', async () => {
 const kickoff = new Date(Date.now()+3600000).toISOString(), sourceAt = new Date().toISOString();
 const nba = {id:'NBA-2',providerId:'2',kickoff,status:'scheduled',teams:{home:{id:'1',name:'Home',abbreviation:'HOM'},away:{id:'2',name:'Away',abbreviation:'AWY'}},
   out:{'1':[{name:'Benched Big',status:'Out',minutes:20},{name:'Maybe Guard',status:'Questionable',minutes:25}]}};
 const row = (athleteId, name, stat, line, value, minutes) => ({eventId:'2',athleteId,team:'1',name,kickoff,sourceAt,stat,line,book:'DraftKings',over:-110,under:-110,side:'over',
   projection:{value,minutes,low:value-5,high:value+5,window:'This season'}});
 const rows = [row('42','Scoring Wing','pts',24.5,27.4,34),row('42','Scoring Wing','reb',5.5,5.7,34),row('43','Posted Guard','pts',18.5,21.0,30),row('43','Posted Guard','ast',6.5,8.1,30),
   row('44','Benched Big','reb',9.5,11.2,28),row('45','Maybe Guard','pts',14.5,12.1,25),row('46','Ticket Forward','reb',7.5,9.4,31),row('46','Ticket Forward','pts',12.5,13.0,31),
   {...row('47','Held Center','pts',10.5,12,20),projection:null,hold:'Recent minutes fell; role needs review'}];
 const picks = [{id:'p1',gameId:'NBA-2',athleteId:'43',stat:'pts',line:18.5,direction:'over',odds:-115,book:'DraftKings',status:'active',posted:true,league:'NBA',kickoff},
   {id:'t1',posted:true,status:'active',league:'NBA',lane:'fun',legs:[{gameId:'NBA-2',athleteId:'46',stat:'reb',title:'Ticket Forward over 7.5 rebounds',player:'Ticket Forward'},{gameId:'NBA-9',athleteId:'99',stat:'pts'}]}];
 const v = views(async path => {
   if (path === 'app/games/NBA-2.json') return {game:nba,generatedAt:'same',matchupPropEvents:['2'],players:[]};
   if (path === 'app/nba-props/2.json') return {rows,generatedAt:'same'};
   if (path === 'app/today.json') return {games:[],picks};
   throw Error(path);
 });
 const page = await v.game({id:nba.id});
 assert.match(page, /<p class="pr-note"><b>My number: 27\.4 points<\/b> · Model leans over \(2\.9 above the line\)<br>Why: 34 minutes expected × 0\.81 points a minute in his full-role games this season\. Not adjusted for the opponent or who is out\.<\/p>/);
 assert.match(page, /My number: 5\.7 rebounds<\/b> · No lean \(within 0\.6 of the line\)/, 'inside 10% of the line is no lean');
 assert.match(page, /My number: 12\.1 points<\/b> · Model leans under \(2\.4 below the line\)/, 'questionable is not out');
 assert.match(page, /My number: 8\.1 assists/, 'his other line keeps its number');
 assert.doesNotMatch(page, /My number: 21 points/, 'never beside my posted play');
 assert.doesNotMatch(page, /My number: 11\.2|My number: 9\.4|My number: 12 points/, 'not for an Out player, a ticket leg or a held role');
 assert.match(page, /My number: 13 points/, 'the ticket player\'s other line is fine');
 assert.match(page, /My number is the model’s estimate, not a play\. The book’s line has been closer more often\./);
 for (const note of page.match(/<p class="pr-note"><b>My number[\s\S]*?<\/p>/g)) assert.doesNotMatch(note.slice(20), /class=|style=|\b(green|red|good|bad)\b|edge|↑|↓|▲|▼|%/, 'plain words only');
 const final = await views(async path => path === 'app/games/NBA-2.json' ? {game:{...nba,status:'final'},generatedAt:'same',matchupPropEvents:['2'],players:[]}
   : path === 'app/nba-props/2.json' ? {rows,generatedAt:'same'} : path === 'app/today.json' ? {games:[],picks:[]} : (() => { throw Error(path); })()).game({id:nba.id});
 assert.doesNotMatch(final, /My number/, 'no number after the final, so nothing reads as a grade');
});

test('a play or ticket leg written with descriptive market words still keeps my number off its line', async () => {
 const kickoff = new Date(Date.now()+3600000).toISOString(), sourceAt = new Date().toISOString();
 const nba = {id:'NBA-2',providerId:'2',kickoff,status:'scheduled',teams:{home:{id:'1',name:'Home',abbreviation:'HOM'},away:{id:'2',name:'Away',abbreviation:'AWY'}}};
 const row = (athleteId, name, stat, line, value) => ({eventId:'2',athleteId,team:'1',name,kickoff,sourceAt,stat,line,book:'DraftKings',over:-110,under:-110,side:'over',
   projection:{value,minutes:30,window:'This season'}});
 const rows = [row('42','Word Play','reb',8.5,10.4),row('42','Word Play','pts',20.5,22.2),row('43','Prefixed Play','pra',30.5,34.1),row('43','Prefixed Play','pts',18.5,21.3),
   row('44','Word Leg','ast',6.5,8.3),row('44','Word Leg','pts',15.5,17.6),row('45','Mystery Leg','pts',12.5,14.4),row('45','Mystery Leg','reb',4.5,6.6),
   row('46','Mystery Play','pts',10.5,13.7),row('47','Title Leg','fg3m',2.5,3.4),row('47','Title Leg','pts',16.5,19.6)];
 const base = {gameId:'NBA-2',direction:'over',odds:-115,book:'DraftKings',status:'active',posted:true,league:'NBA',kickoff};
 const picks = [{...base,id:'p1',athleteId:'42',market:'rebounds',line:8.5},{...base,id:'p2',athleteId:'43',market:'player_points_rebounds_assists',line:30.5},
   {...base,id:'p3',athleteId:'46',market:'player',line:10.5},
   {id:'t1',posted:true,status:'active',league:'NBA',lane:'fun',legs:[{gameId:'NBA-2',athleteId:'44',stat:'assists'},{gameId:'NBA-2',athleteId:'45',market:'player'},
     {gameId:'NBA-2',athleteId:'47',title:'Title Leg over 2.5 threes',player:'Title Leg'},{gameId:'NBA-9',athleteId:'99',stat:'pts'}]}];
 const v = views(async path => {
   if (path === 'app/games/NBA-2.json') return {game:nba,generatedAt:'same',matchupPropEvents:['2'],players:[]};
   if (path === 'app/nba-props/2.json') return {rows,generatedAt:'same'};
   if (path === 'app/today.json') return {games:[],picks};
   throw Error(path);
 });
 const page = await v.game({id:nba.id});
 for (const gone of ['10.4','34.1','8.3','14.4','6.6','13.7','3.4']) assert.doesNotMatch(page, new RegExp(`My number: ${gone.replace('.','\\.')} `), gone);
 for (const kept of ['22.2','21.3','17.6','19.6']) assert.match(page, new RegExp(`My number: ${kept.replace('.','\\.')} points`), kept);
 assert.match(page, /My play: over 8\.5 at [−-]115[\s\S]*My play: over 30\.5/, 'the word "rebounds" is the reb line');
});
