'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const C = require('../site/core.js');
const L = require('../site/live.js');
const P = require('../site/personal.js');
const source = fs.readFileSync('site/app.js', 'utf8');
const moreSource = fs.readFileSync('site/app-more.js', 'utf8');
const playerSource = fs.readFileSync('site/app-player.js', 'utf8');

const loadBrowserApi = () => {
  const sandbox = {
    module: { exports: {} }, exports: {}, KRCore: C, KRLive: L, KRPersonal: P,
    document: { querySelector: () => null }, location: { hash: '' },
    localStorage: { getItem: () => null, setItem: () => {} },
    console, URL, URLSearchParams, Intl, Date, Math, Map, Set, Promise,
    AbortController, TextEncoder, TextDecoder, setTimeout, clearTimeout, setInterval, clearInterval,
  };
  sandbox.globalThis = sandbox;
  sandbox.self = sandbox;
  sandbox.window = sandbox;
  vm.runInNewContext(source, sandbox, { filename: 'site/app.js' });
  vm.runInNewContext(moreSource, sandbox, { filename: 'site/app-more.js' });
  vm.runInNewContext(playerSource, sandbox, { filename: 'site/app-player.js' });
  return { api: sandbox.module.exports, factory: ctx => ({ ...sandbox.KRMore(ctx), ...sandbox.KRPlayer(ctx) }) };
};

test('the real app shared interface renders every lazy view with fixture data', async () => {
  const { api, factory } = loadBrowserApi();
  assert.equal(typeof api.moreContext, 'function');
  assert.equal(typeof factory, 'function');

  const base = api.moreContext();
  assert.equal(typeof base.wl, 'function');
  assert.equal(typeof base.opponentTrendText, 'function', 'the lazy player page receives its opponent-adjusted trend helper');
  Object.assign(base.state, {
    league: 'ALL', record: { season: 'current', phase: 'current', q: '' },
    watchlist: [], ticket: [], stake: { amount: 1, mode: 'units', unit: 20 },
    arb: { first: 150, second: -130, bankroll: 100 },
  });
  const today = { games: [], picks: [], freshness: {}, health: [], generatedAt: '2026-10-08T18:00:00Z' };
  const routeFixture = { climbRoute: { run: 3, step: 2, saved: 42,
    weekly: {weekStart:'2026-10-19',posted:1,maximum:3,remaining:2},
    image: 'data/cards/climb-route.png', rows: [
      { kind: 'cashed', step: 1, league: 'CFB', day: 'THU 10/8', clock: '7 PM',
        bet: 50, cashes: 81, bank: 16, legs: [{ title: 'Iowa +4.5', odds: -110,
          book: 'FanDuel', href: '#pick/real-rung' }] },
      { kind: 'next', step: 2, league: 'NFL', day: 'SUN 10/11', clock: '1 PM',
        bet: 65, cashes: 106, bank: 21, legs: [] },
    ] } };
  const team = { id: '1', name: 'Fixture Team', abbr: 'FIX', color: '#123456', games: [], defense: [] };
  const context = api.moreContext({
    etDay: () => '2026-10-22',
    get: async path => path === 'app/record.json' ? routeFixture : today,
    maybe: async path => path === 'app/teams/CFB/1.json' ? team
      : path === 'app/players/CFB.json' ? { season: 2026, players: [] }
      : path === 'scoreboard.json' ? { picks: { rows: [] } } : null,
    allPicks: async () => [],
    teamDirectory: async () => ({ teams: { 1: team }, defense: { season: 2026, rows: [] } }),
    lineData: async () => ({ lines: [] }),
    ticketRows: async () => [],
    ticketSummary: () => '<p>Ticket fixture</p>',
  });
  const views = factory(context);
  const cases = [
    ['record', views.record, { tab: 'official' }],
    ['fun', views.record, { tab: 'fun' }], ['chef', views.record, { tab: 'chef' }], ['double', views.record, { tab: 'double' }], ['all', views.record, { tab: 'all' }],
    ['climb', views.record, { tab: 'climb' }],
    ['start', views.start, {}],
    ['saved', views.saved, {}],
    ['ticket', views.ticket, {}],
    ['arbs', views.arbs, {}],
    ['schedule', views.schedule, {}],
    ['status', views.status, {}],
    ['feedback', views.feedback, {}],
    ['more', views.more, {}],
    ['glossary', views.glossary, {}],
    ['lab', views.lab, {}],
    ['vegas', views.vegas, {}],
  ];
  assert.equal(views.responsible, undefined);
  assert.equal(views.team, undefined, 'the team page lives in the Games bundle');
  const moreHtml = await views.more({});
  assert.doesNotMatch(moreHtml, /Responsible gaming|#responsible/);
  for (const [name, render, route] of cases) {
    const html = await render(route);
    assert.equal(typeof html, 'string', name);
    assert.match(html, /<h1/, name);
    assert.doesNotMatch(html, /Something did not load|is not defined/, name);
  }
  const climbHtml = await views.record({ tab: 'climb' });
  assert.match(climbHtml, /climb-route\.png/);
  assert.match(climbHtml, /#pick\/real-rung/);
  assert.doesNotMatch(climbHtml, /Next step · not posted yet/);
  assert.match(climbHtml, /Posted steps and actual returns/);
  assert.doesNotMatch(climbHtml, /typical −160|standalone Thursday and Monday|alternate-line legs|Target combined odds|steps used across|NBA is research-only/);
});

test('the Climb page leads with the dated break note and keeps past runs and lifetime dollars (owner, Nov 30)', async () => {
  const { api, factory } = loadBrowserApi();
  Object.assign(api.moreContext().state, { league: 'ALL', record: { season: 'current', phase: 'current', q: '' }, watchlist: [], ticket: [] });
  const rung = (id, step, result, ladder, kickoff) => ({ id, kind: 'parlays', parlayType: 'ladder', league: 'NFL', legs: ['Leg A over 40.5'],
    displayTitle: `Climb step ${step}`, odds: -150, book: 'FanDuel', kickoff, publishedAt: kickoff, result, posted: true, status: 'active', ladder: { step, run: 1, ...ladder } });
  const past = [rung('r1', 1, 'win', { stake: 50, payout: 81, fullRollover: true }, '2026-11-01T17:00:00Z')];
  const record = { climbRoute: { run: 2, step: 1, image: 'data/cards/climb-route.png', rows: [] },
    climbBreak: { until: '2026-12-26', note: 'The Climb is on break. Back after Christmas.' } };
  const context = (picks, recordData) => api.moreContext({ get: async path => path === 'app/record.json' ? recordData : { games: [], picks: [] },
    maybe: async () => null, allPicks: async () => picks });
  const paused = await factory(context(past, record)).climb({});
  assert.match(paused, /<h1>\$50 to \$1,000, one step at a time<\/h1>[\s\S]*The Climb is on break\. Back after Christmas\./);
  assert.doesNotMatch(paused, /Current climb<\/small>|not posted yet|being checked|hasn’t been posted|climb-route\.png/);
  assert.match(paused, /🎄 <b>The Climb is on break\. Back after Christmas\.<\/b>[\s\S]*Climb #1 picks up at step 2 with \$81\./);
  assert.match(paused, /class="cl-fill" style="width:16\.1%"/, 'the best climb ($81) marked on the log road from $50 to $1,000');
  assert.match(paused, /Best climb so far: <b>\$81<\/b> · climb #1/);
  assert.match(paused, /Steps cashed<\/small><b class="num">1 of 1<\/b>[\s\S]*Longest run<\/small><b class="num">1 straight/);
  assert.match(paused, /Banked so far[\s\S]*Lifetime in dollars: \$50 wagered, \$81 returned · Net <b>\+\$31<\/b>[\s\S]*Every climb/, 'lifetime dollars and every past step stay');
  assert.match(paused, /<b>Climb #1<\/b><span class="cl-story">1 cashed · peaked at \$81 · still climbing<\/span>[\s\S]*#pick\/r1/);
  const open = [...past, { ...rung('r2', 2, null, { stake: 81, fullRollover: true }, '2026-12-05T17:00:00Z') }];
  const live = await factory(context(open, record)).climb({});
  assert.doesNotMatch(live, /on break/, 'an open step always shows; the note does not hide it');
  assert.match(live, /A step is open now/);
  assert.match(live, /Climb #1 · step 2 is live<\/b>: \$81 riding/);
  assert.match(live, /class="cl-now"/);
  const after = await factory(context(past, { ...record, climbBreak: null })).climb({});
  assert.match(after, /Current climb #1 · step 2<\/b>: \$81 of \$1,000/, 'when the build stops sending the note, the run status returns by itself');
  const lost = [...past, rung('r3', 2, 'loss', { stake: 81, fullRollover: true }, '2026-11-08T17:00:00Z')];
  const ended = await factory(context(lost, record)).climb({});
  assert.match(ended, /cl-dot hit[\s\S]*cl-dot miss[\s\S]*<b>Climb #1<\/b><span class="cl-story">1 cashed · peaked at \$81 · ended at step 2<\/span>/,
    'a climb that missed keeps every step and says where it ended');
  assert.match(ended, /Net <b>−\$50<\/b>/, 'a losing lifetime stays visible in the ledger line');
});

test('NFL bonus index ranks progress across stats and filters via a shareable route', async () => {
  const { api, factory } = loadBrowserApi();
  const bonusData = require('../data/nfl-contract-bonuses.json');
  const gameId = 'NFL-401873069';
  const [report] = bonusData[gameId];
  const [, cashman] = bonusData['NFL-401873084'];
  const reports = [
    { ...report, gameId, gamePage: true, team: 'NYG', matchup: 'JAX at NYG', kickoff: '2026-11-22T21:25Z' },
    { ...cashman, playerPage: false, team: 'MIN', matchup: 'ATL at MIN', kickoff: '2026-11-29T18:00Z' },
  ];
  const views = factory(api.moreContext({ get: async path => {
    assert.equal(path, 'app/contract-bonuses.json');
    return { reports };
  } }));
  assert.match(await views.more(), /href="#bonuses"/);
  const all = await views.bonuses(api.model.resolve('#bonuses'));
  assert.deepEqual([...all.matchAll(/<h2>([^<]+)<\/h2>/g)].map(match => match[1]),
    ['Receptions', 'Sacks', 'Receiving yards', 'Receiving TDs']);
  assert.match(all, /5 more needed[\s\S]*91\.7% of target/);
  assert.ok(all.includes(`#game/${gameId}#contract-bonuses`));
  const filtered = await views.bonuses(api.model.resolve('#bonuses/Receiving%20yards'));
  assert.match(filtered, /<h2>Receiving yards<\/h2>[\s\S]*75 more needed/);
  assert.doesNotMatch(filtered, /<h2>(Receptions|Receiving TDs)<\/h2>/);
  assert.match(filtered, /href="#bonuses\/Receiving%20yards" aria-current="page"/);
  const sacks = await views.bonuses(api.model.resolve('#bonuses/Sacks'));
  assert.match(sacks, /<b>Blake Cashman<\/b>[\s\S]*0\.5 more needed[\s\S]*4\.5 of 5/);
  assert.doesNotMatch(sacks, /#player\/NFL\/3728281|Isaiah Likely/);
});

test('Results tracks daily Chef designations and keeps legacy picks in Every result', async () => {
  const { api, factory } = loadBrowserApi();
  const legacy = { id: 'legacy-chef', league: 'CFB', season: 2026, kind: 'props', lane: 'chef_pick', posted: true, featured: true,
    riskUnits: 2, odds: -110, result: 'loss', kickoff: '2026-10-28T00:00Z', title: 'Legacy player over 2.5 catches' };
  const daily = { ...legacy, id: 'daily-chef', lane: 'best_bet', dailyChefDay: '2026-10-28', featured: false, riskUnits: 1,
    odds: 120, result: 'win', kickoff: '2026-10-28T23:00Z', title: 'Daily player over 20.5 yards' };
  const ctx = api.moreContext({ allPicks: async () => [legacy, daily], get: async () => ({}), maybe: async () => null });
  Object.assign(ctx.state, { league: 'CFB', record: { season: 'current', phase: 'current', q: '' } });
  const html = await factory(ctx).record({ tab: 'official' });
  const chef = await factory(ctx).record({ tab: 'chef' });
  assert.match(chef, /aria-label="Chef’s Picks record"[\s\S]*?<small>This season<\/small><b class="num">1–0<\/b><span class="green">\+1\.20u<\/span>/);
  assert.match(chef, /#pick\/daily-chef/);
  assert.doesNotMatch(chef, /#pick\/legacy-chef/, 'only a pick named Chef’s Pick of its day counts on the Chef tab');
  const history = html.split('Every result')[1].split('</section>')[0];
  assert.match(history, /#pick\/daily-chef/);
  assert.match(history, /#pick\/legacy-chef/);
  assert.match(html, /<small>This season<\/small><b class="num">1–1<\/b><span class="red">−0\.80u<\/span>/);
});


test('Results splits moneylines from spreads and uses saved graded estimates', async () => {
  const { api, factory } = loadBrowserApi();
  const pick = {league:'CFB', season:2026, kind:'gamePicks', lane:'best_bet',
    posted:true, riskUnits:1, odds:100, kickoff:'2026-10-28T00:00Z', title:'Example'};
  const picks = [
    {...pick,id:'ml',marketType:'moneyline',result:'win',probabilityAtPublication:{calibrated:true,chance:.55}},
    {...pick,id:'spread',marketType:'spread',result:'loss',earlyExit:true,probabilityAtPublication:{calibrated:true,chance:.56}},
    {...pick,id:'push',marketType:'spread',result:'push',probabilityAtPublication:{calibrated:true,chance:.65}},
    {...pick,id:'held',marketType:'total',result:'win',probabilityAtPublication:{calibrated:false,chance:.66}},
  ];
  const ctx = api.moreContext({allPicks:async()=>picks,get:async()=>({}),maybe:async()=>null});
  Object.assign(ctx.state,{league:'CFB',record:{season:'current',phase:'current',q:''}});
  const html = await factory(ctx).record({tab:'official'});
  const all = [...picks, ...[1, 2, 3, 4, 5].flatMap(i => [{...pick,id:`m${i}`,marketType:'moneyline',result:'loss'}, {...pick,id:`s${i}`,marketType:'spread',result:'win'}])];
  const split = await factory(api.moreContext({allPicks:async()=>all,get:async()=>({}),maybe:async()=>null})).record({tab:'official'});
  assert.match(split, /<b>CFB spreads<\/b><span><span class="ww-wl">5–1–1<\/span> · 83%<\/span><\/div><b class="ww-u num green">\+4\.00u/);
  assert.match(split, /<b>CFB teams to win<\/b><span><span class="ww-wl">1–5<\/span> · 17%<\/span><\/div><b class="ww-u num red">−4\.00u/);
  const calibration = html.split('Posted win chances vs results')[1].split('</details>')[0];
  assert.match(calibration, /50–&lt;60%[\s\S]*55\.5%[\s\S]*1\/2 · 50\.0%/);
  assert.doesNotMatch(calibration, /60–&lt;70%/);
});

test('an empty Results tab says so instead of showing a blank record', async () => {
  const { api, factory } = loadBrowserApi();
  const ctx = api.moreContext({ allPicks: async () => [], get: async () => ({}), maybe: async () => null });
  Object.assign(ctx.state, { league: 'CFB', record: { season: 'current', phase: 'current', q: '' } });
  const html = await factory(ctx).record({ tab: 'chef' });
  assert.match(html, /<small>This season<\/small><b class="num">0–0<\/b>/);
  assert.match(html, /Nothing settled yet\. Plays show here once their games are final\./);
  assert.doesNotMatch(html, /What’s working|undefined|NaN/);
});

test('NBA record keeps posted player terms and voids separate from team margins', async()=>{
 const {api,factory}=loadBrowserApi();
 const p={id:'NBA-prop-test',league:'NBA',kind:'props',lane:'best_bet',posted:true,season:new Date().getUTCFullYear()+1,
   marketType:'prop',market:'ast',player:'Real Player',athleteId:'12',stat:'ast',direction:'over',line:5.5,
   odds:-110,book:'DraftKings',riskUnits:.5,kickoff:new Date().toISOString(),result:'void',actual:null,
   title:'Real Player OVER 5.5 assists',displayTitle:'Real Player OVER 5.5 assists'};
 const ctx=api.moreContext({get:async()=>({games:[],picks:[],communityPicks:[]}),maybe:async()=>null,allPicks:async()=>[p]});
 ctx.state.league='NBA';const views=factory(ctx);
 const html=await views.record({tab:'official'});
 assert.match(html,/Real Player over 5.5 assists/);assert.match(html,/void/);assert.match(html,/0.5u/);assert.doesNotMatch(html,/final null|undefined/);
});

test('Results shows whether the market moved our way before each game, by sport, as a read and not a result', async()=>{
 const {api,factory}=loadBrowserApi();
 const base={league:'NBA',kind:'props',lane:'best_bet',posted:true,season:new Date().getUTCFullYear()+1,marketType:'prop',market:'reb',
   direction:'over',line:6.5,odds:-110,book:'DraftKings',riskUnits:1,kickoff:'2026-11-28T00:00:00Z',result:'win'};
 const picks=[{...base,id:'a',displayTitle:'A over 6.5 rebounds',title:'A over 6.5 rebounds',marketMove:{moved:'toward',odds:-130,line:6.5,minutesBefore:120,points:3.6}},
   {...base,id:'b',displayTitle:'B over 6.5 rebounds',title:'B over 6.5 rebounds',marketMove:{moved:'against',odds:-110,line:5.5,minutesBefore:45,points:null}},
   {...base,id:'c',displayTitle:'C over 6.5 rebounds',title:'C over 6.5 rebounds'}];
 const ctx=api.moreContext({get:async()=>({games:[],picks:[],communityPicks:[]}),maybe:async()=>null,allPicks:async()=>picks});
 ctx.state.league='ALL';const html=await factory(ctx).record({tab:'official'});
 assert.match(html,/Did the market move our way\?[\s\S]*<td>NBA<\/td><td class="n">1<\/td><td class="n">1<\/td><td class="n">0<\/td>/,'only measured plays are counted');
 assert.match(html,/it is not a result/);
 assert.match(html,/market moved our way before tip \(-130 at 6\.5, read 2 h before\)/);
 assert.match(html,/market moved against us before tip \(-110 at 5\.5, read 45 min before\)/);
});

test('NBA milestone board groups verified history by matchup and keeps milestones separate from prices', async()=>{
 const {api,factory}=loadBrowserApi(), kickoff=new Date(Date.now()+3600000).toISOString(), checked=new Date().toISOString();
 const keys=['pts','reb','ast','fg3m','pra','pa','pr','ra','min','fgm','fga','ftm','fta','stl','blk','tov','plusMinus'];
 const values=[12,4,3,1,19,15,16,7,30,4,8,3,4,1,0,1,5];
 const rows=Array.from({length:6},(_,i)=>[`g${i}`,`2026-11-${String(i+1).padStart(2,'0')}`,2027,0,2,'1','2',i%2,'BBB',...values]);
 // His last game stays recent: the board drops anyone idle 21 days, and a fixed date here blocked every publish on Dec 3.
 const lastGame=new Date(Date.now()-3*86400000).toISOString().slice(0,10);
 const index={season:2027,shards:2,players:[['1','Example Guard','G','1','AAA',lastGame,6,{games:6,minutes:30,values:{pts:17.3,ast:8.6}}]]};
 const games={games:[{id:'NBA-77',providerId:'77',kickoff,status:'scheduled',teams:{away:{id:'1',name:'Alpha Aces',shortName:'Aces',abbreviation:'AAA'},home:{id:'2',name:'Beta Bears',shortName:'Bears',abbreviation:'BBB'}}}]};
 const props={rows:[{eventId:'77',athleteId:'1',stat:'pts',kickoff,line:11.5,over:-110,under:100,book:'DraftKings',sourceAt:checked,projection:{value:17.3}}]};
 const ctx=api.moreContext({get:async path=>path==='app/players/NBA.json'?index:path==='app/nba.json'?games:path==='app/nba-props.json'?props:path==='app/players/NBA/1.json'?{keys,players:{1:{name:'Example Guard',pos:'G',projection:index.players[0][7],rows}}}:null,
   maybe:async path=>path==='app/nba-props.json'?props:null});
 ctx.state.league='NBA';
 const html=await factory(ctx).basketballMilestones({league:'NBA'});
 assert.match(html,/Alpha Aces/);assert.match(html,/Example Guard/);assert.match(html,/10\+ PTS/);
 assert.match(html,/L5[\s\S]*5\/5/);assert.match(html,/Book main line 11\.5/);
 const noModel=(page,where)=>assert.doesNotMatch(page,/17\.3|8\.6|18\.4|Kook’n|projection/i,`${where}: the page shows what he has done, never our number for him`);
 noModel(html,'milestones');
 assert.match(html,/line=9\.5/);assert.match(html,/Historical hit rate · not a probability/);
 assert.match(html,/line=9\.5&amp;direction=over&amp;game=NBA-77/);
 assert.match(html,/Milestone price not verified/);assert.doesNotMatch(html,/90% chance|best bet/i);
 const views=factory(ctx);
 const chart=await views.player({league:'NBA',id:'1',stat:'pts',line:'9.5',direction:'over'});
 assert.match(chart,/<small>Chart line<\/small><b class="num">9\.5/);
 assert.match(chart,/6 of 6 over 9\.5 in the games shown/);
 assert.doesNotMatch(chart,/DraftKings|11\.5 -110/);
 noModel(chart,'milestone chart');
 ctx.state.player.key=null;
 const exact=await views.player({league:'NBA',id:'1',stat:'pts',line:'11.5',direction:'under'});
 assert.match(exact,/<small>Book line<\/small><b class="num">11\.5/);
 assert.match(exact,/Under 11\.5 \+100<\/b> at DraftKings/);
 assert.match(exact,/0 of 6 under 11\.5 in the games shown/);
 assert.doesNotMatch(exact,/Availability:/);
 noModel(exact,'book line chart');
 props.rows.push({ ...props.rows[0], book:'FanDuel', under:-115, sourceAt:new Date(Date.now()-1000).toISOString() });
 ctx.state.player.key=null;
 const selectedBook=await views.player({league:'NBA',id:'1',stat:'pts',line:'11.5',direction:'under',book:'FanDuel'});
 assert.match(selectedBook,/Under 11\.5 -115<\/b> at FanDuel/);
 props.rows.pop();
 const laterKickoff = new Date(Date.parse(kickoff) + 86400000).toISOString();
 games.games.push({ ...games.games[0], id:'NBA-78', providerId:'78', kickoff:laterKickoff });
 props.rows.push({ ...props.rows[0], eventId:'78', kickoff:laterKickoff, under:-125, projection:{value:18.4} });
 ctx.state.player.key=null;
 const selectedGame=await views.player({league:'NBA',id:'1',stat:'pts',line:'11.5',direction:'under',book:'DraftKings',game:'NBA-78'});
 assert.match(selectedGame,/Under 11\.5 -125<\/b> at DraftKings/);
 assert.doesNotMatch(selectedGame,/Under 11\.5 \+100/,'the other game keeps its own price');
 noModel(selectedGame,'second game');
 props.rows.pop();
 games.games.pop();
 props.rows[0].hold='Availability: Questionable';
 props.rows[0].projection=null;
 ctx.state.player.key=null;
 const held=await views.player({league:'NBA',id:'1',stat:'pts',line:'11.5',direction:'under'});
 assert.match(held,/<b>Status:<\/b> Availability: Questionable/,'an injury status stays beside the line');
 noModel(held,'questionable player');
 assert.match(held,/0 of 6 under 11\.5 in the games shown/);
 const milestoneHold=await views.basketballMilestones({league:'NBA'});
 assert.match(milestoneHold,/Book main line 11\.5[^<]*Check his status/);
 assert.equal((milestoneHold.match(/Check his status/g)||[]).length,(milestoneHold.match(/class="milestone-row"/g)||[]).length,'every row for a questionable player says so, priced or not');
 assert.doesNotMatch(html,/Check his status/);
 noModel(milestoneHold,'questionable milestones');
});


test('NBA charts use the selected matchup file and keep an unrecorded stat on its own line', async () => {
  const {api,factory}=loadBrowserApi(), seen=[];
  const generatedAt=new Date().toISOString(), kickoff=new Date(Date.now()+3600000).toISOString();
  const index={season:2027,shards:2,players:[['1','Example Guard','G','1','AAA']]};
  const game={id:'NBA-77',providerId:'77',kickoff,teams:{away:{id:'1',name:'Alpha'},home:{id:'2',name:'Beta'}}};
  const row={eventId:'77',athleteId:'1',stat:'ast',line:4.5,over:-114,under:100,book:'FanDuel',sourceAt:generatedAt,kickoff,
    projection:{value:5.2,low:2,high:8,minutes:27.5},currentRole:{minutes:[22,28,27]}};
  const ctx=api.moreContext({get:async path=>{
    seen.push(path);
    if (path==='app/players/NBA.json') return index;
    if (path==='app/players/NBA/1.json') return {keys:['pts'],players:{'1':{name:'Example Guard',pos:'G',
      rows:[['5','2026-11-11',2027,0,2,'1','2',0,'BBB',12]]}}};
    if (path==='app/nba.json') return {generatedAt,games:[game],matchupPropEvents:['77']};
    if (path==='app/nba-props/77.json') return {generatedAt,rows:[row]};
    throw Error(path);
  }});
  const views=factory(ctx);
  const linked=await views.player({league:'NBA',id:'1',stat:'ast',line:'4.5',direction:'over',book:'FanDuel',game:'NBA-77'});
  assert.match(linked,/href="#game\/NBA-77">‹ Matchup/);
  assert.match(linked,/id="nba-stat">Assists/);
  assert.match(linked,/Over 4\.5 -114<\/b> at FanDuel/);
  assert.match(linked,/Recent workload:<\/b> 22 \/ 28 \/ 27 minutes/);
  ctx.state.player.key=null;
  const moved=await views.player({league:'NBA',id:'1',stat:'ast',line:'4.5',direction:'over',book:'DraftKings',game:'NBA-77'});
  assert.match(moved,/<small>Chart line<\/small><b class="num">4\.5/,'a book with no quote here leaves a chart line, never another book\'s price');
  assert.doesNotMatch(moved,/-114|at FanDuel|at DraftKings|Book line/);
  assert.doesNotMatch(linked+moved,/Kook’n (?:range|minutes|projection)|5\.2|27\.5|2–8/,'our number, its range and its minutes are on neither');
  assert.match(linked,/No recorded values for this stat/);
  assert.doesNotMatch(linked,/figcaption|0 of 0/);
  assert.deepEqual(seen.filter(path=>path.includes('nba-props')),['app/nba-props/77.json','app/nba-props/77.json']);
  seen.length=0;
  ctx.state.player.key=null;
  const history=await views.player({league:'NBA',id:'1',stat:'pts',game:'NBA-88'});
  assert.match(history,/id="nba-stat">Points/);
  assert.match(history,/Recorded game results/);
  assert.ok(!seen.some(path=>path.includes('nba-props')));
});

test('a completed matchup chart uses the pregame sample and no projection', async () => {
  const {api,factory}=loadBrowserApi();
  const game={id:'CBB-77',kickoff:'2026-11-10T03:00:00Z',status:'final',
    teams:{away:{id:'1',name:'Alpha'},home:{id:'2',name:'Beta'}}};
  const keys=['pts'], entry=['1','Example Guard','G','1','AAA'];
  const rows=[['5','2026-11-08',2027,0,2,'1','2',0,'BBB',12],
    ['77','2026-11-09',2027,0,2,'1','2',0,'BBB',40],
    ['81','2026-11-12',2027,0,2,'1','3',0,'CCC',36]];
  const files={
    'app/players/CBB.json':{season:2027,shards:2,players:[entry]},
    'app/players/CBB/1.json':{keys,players:{'1':{name:'Example Guard',pos:'G',rows,projection:{status:'ready',values:{pts:22}}}}},
    'app/cbb.json':{games:[]},
    'sports.json':{leagues:{CBB:{games:[game]}}}
  };
  const views=factory(api.moreContext({get:async path=>files[path],maybe:async path=>files[path]}));
  const html=await views.player({league:'CBB',id:'1',stat:'pts',line:'16.5',game:'CBB-77'});
  assert.match(html,/at Beta/);
  assert.match(html,/Points: 12 against 16\.5/);
  assert.match(html,/<small>Season average<\/small><b class="num">12</,'the game itself and later games stay out of the averages');
  assert.doesNotMatch(html,/gameId\/(77|81)|<b class="num">22<\/b>|Kook’n|projection/i);
});

test('NBA Prop Finder search uses the complete matchup quotes and keeps the unfiltered preview small', async () => {
 const {api,factory}=loadBrowserApi(), now=Date.now();
 const kickoff=new Date(now+3600000).toISOString(), generatedAt=new Date(now-60000).toISOString();
 const game={id:'NBA-77',providerId:'77',kickoff,status:'scheduled'};
 const featured={eventId:'77',athleteId:'1',name:'Featured Guard',stat:'pts',kickoff,line:10.5,over:-110,
   side:'over',book:'FanDuel',sourceAt:generatedAt,projection:{value:12}};
 const quote={...featured,athleteId:'2',name:'Rotation Guard',line:8.5,book:'DraftKings'};
 const files={'app/players/NBA.json':{players:[]},'app/nba.json':{games:[game],matchupPropEvents:['77'],generatedAt},
   'app/nba-props.json':{rows:[featured],generatedAt},'app/nba-props/77.json':{rows:[featured,quote],generatedAt}};
 const paths=[];
 const read=async path=>{paths.push(path);return files[path];};
 const ctx=api.moreContext({get:read,maybe:read}),views=factory(ctx);
 assert.doesNotMatch(await views.basketballPlayers({league:'NBA'}),/Rotation Guard/);
 assert.ok(!paths.includes('app/nba-props/77.json'));
 ctx.state.players.q='Rotation Guard';
 assert.match(await views.basketballPlayers({league:'NBA'}),/line=8\.5&amp;direction=over&amp;book=DraftKings&amp;game=NBA-77/);
 assert.ok(paths.includes('app/nba-props/77.json'));
});

test('basketball prop finder links short histories and exact saved prices without false lean styling', async () => {
 const { api, factory } = loadBrowserApi();
 const now = Date.now(), kickoff = new Date(now + 3600000).toISOString();
 const index = { players: [['1','Aidan McDowell','G','10','SHSU','2026-11-11',1,null],
   ['2','Bench Guard','G','10','SHSU','2026-11-10',2,null]] };
 const row = { eventId:'77', athleteId:'1', name:'Aidan McDowell', teamAbbr:'SHSU', kickoff, stat:'pts', line:15.5,
   over:102, under:-120, side:'under', book:'DraftKings', sourceAt:new Date(now - 5 * 3600000).toISOString(),
   projection:{value:13.2}, favorite:true };
 const props = { rows:[row] };
 const ctx = api.moreContext({ get:async () => index, maybe:async () => props });
 ctx.state.players.q = 'mcdowell aidan';
 const views = factory(ctx);
 let html = await views.basketballPlayers({ league:'CBB' });
 assert.match(html, /#player\/CBB\/1\?stat=pts[\s\S]*1 recorded game[\s\S]*Game log/);
 assert.doesNotMatch(html, /Bench Guard|No recorded player/);
 html = await views.basketballPlayers({ league:'NBA' });
 assert.match(html, /stat=pts&amp;line=15\.5&amp;direction=over&amp;book=DraftKings&amp;game=NBA-77/, 'with both prices the finder reads the over');
 assert.match(html, /Over \+102 · Under -120 · DraftKings · Earlier quote/);
 assert.match(html, /Saved line/);
 assert.match(html, /<b class="num">48%<\/b><span>Fair chance, over<\/span>/, 'the book\'s own prices with the margin removed');
 assert.doesNotMatch(html, /13\.2|Our number|Research lean|vs line/, 'the finder shows the book\'s line and prices, not ours');
 row.sourceAt = new Date(now).toISOString();
 assert.doesNotMatch(await views.basketballPlayers({ league:'NBA' }), /Research lean/, 'a fresh favorite is still not styled as a lean');
 props.rows.push({ ...row, stat:'ast', hold:'Availability: Questionable', projection:null });
 html = await views.basketballPlayers({ league:'NBA' });
 assert.match(html, /Player directory/);
 assert.doesNotMatch(html, /13\.2|Research lean/);
});

test('the NFL 1Q slate ranks selected season averages and keeps recorded zeroes', async () => {
  const { api, factory } = loadBrowserApi();
  const make = (id, name, averages) => ({ id, name, averages, team: 'BUF',
    gameId: 'NFL-1', kickoff: '2026-11-29T18:00Z' });
  const players = [
    make('1', 'Zero Player', { recYds: [0, 3] }),
    make('2', 'Top Player', { recYds: [18, 5], rec: [2, 5] }),
    make('2', 'Duplicate Player', { recYds: [20, 5] }),
    make('3', 'Carries Only', { rushYds: [15, 4] }),
  ];
  const views = factory(api.moreContext({ get: async () => ({ players }) }));
  const html = await views['first-quarter'](api.model.resolve('#first-quarter/recYds'));
  assert.match(html, /href="#first-quarter\/recYds" aria-current="page"/);
  assert.match(html, /Top Player[\s\S]*Zero Player[\s\S]*class="n">0(?:\.0)?<\/td><td class="n">3/);
  assert.doesNotMatch(html, /Duplicate Player|Carries Only/);
});

test('from run 6 the Climb page is the Christmas Tasting Menu, one shot (owner, Dec 7)', async () => {
  const { api, factory } = loadBrowserApi();
  Object.assign(api.moreContext().state, { league: 'ALL', record: { season: 'current', phase: 'current', q: '' }, watchlist: [], ticket: [] });
  const rung = (id, run, step, result, stake, kickoff) => ({ id, kind: 'parlays', parlayType: 'ladder', league: 'NFL', legs: ['Leg A over 40.5'],
    displayTitle: `Climb step ${step}`, odds: -150, book: 'FanDuel', kickoff, publishedAt: kickoff, result, posted: true, status: 'active',
    ladder: { step, run, stake, payout: stake * 1.6, fullRollover: true } });
  const past = [1, 2, 3, 4, 5].map(run => rung(`r${run}`, run, 1, 'loss', 50, `2026-11-0${run}T17:00:00Z`));
  const context = picks => api.moreContext({ get: async path => path === 'app/record.json' ? { climbRoute: { run: 6, step: 1, rows: [] }, climbBreak: null } : { games: [], picks: [] },
    maybe: async () => null, allPicks: async () => picks });
  const waiting = await factory(context(past)).climb({});
  assert.match(waiting, /<h1>\$50 to \$500 by Christmas, then on to \$1,000<\/h1>/);
  assert.match(waiting, /Course 1 \(Amuse-bouche\) is next<\/b>: \$50 rides/);
  assert.match(waiting, /🍰 \$500[\s\S]*🌙 \$1K/);
  assert.match(waiting, /One shot: a miss ends the menu, with no restart/);
  assert.doesNotMatch(waiting, /on break|next one starts fresh/);
  const live = await factory(context([...past, rung('c1', 6, 1, null, 50, '2026-12-10T17:00:00Z')])).climb({});
  assert.match(live, /Tasting Menu · course 1 is live<\/b>: \$50 riding/);
});

test('from run 7 the Climb page is Low & Slow, the Christmas roast (owner, Dec 11)', async () => {
  const { api, factory } = loadBrowserApi();
  Object.assign(api.moreContext().state, { league: 'ALL', record: { season: 'current', phase: 'current', q: '' }, watchlist: [], ticket: [] });
  const rung = (id, run, step, result, stake, kickoff, extra = {}) => ({ id, kind: 'parlays', parlayType: 'ladder', league: 'NFL', legs: ['Bills moneyline'],
    displayTitle: `Climb step ${step}`, odds: -420, book: 'FanDuel', kickoff, publishedAt: kickoff, result, posted: true, status: 'active',
    ladder: { step, run, stake, payout: Math.round(stake * 123.81) / 100, fullRollover: true, ...extra } });
  const past = [1, 2, 3, 4, 5, 6].map(run => rung(`r${run}`, run, 1, 'loss', 50, `2026-11-0${run}T17:00:00Z`));
  const context = picks => api.moreContext({ get: async path => path === 'app/record.json' ? { climbRoute: { run: 7, step: 1, rows: [] }, climbBreak: null } : { games: [], picks: [] },
    maybe: async () => null, allPicks: async () => picks });
  const waiting = await factory(context(past)).climb({});
  assert.match(waiting, /<h1>\$50 to \$1,000 by Christmas Day<\/h1>/);
  assert.match(waiting, /Low &amp; Slow|Low & Slow/);
  assert.match(waiting, /Hour 1 is next<\/b>: \$50 rides/);
  assert.match(waiting, /🔥 DONE \$1K/);
  assert.match(waiting, /One shot: a loss burns it, with no restart/);
  assert.doesNotMatch(waiting, /Tasting Menu|Amuse-bouche|on break/);
  const live = await factory(context([...past, rung('c1', 7, 1, null, 50, '2026-12-12T17:00:00Z', { course: 'Hour 1' })])).climb({});
  assert.match(live, /Low &amp; Slow · hour 1 is in the oven<\/b>: \$50 riding/);
  const burnt = await factory(context([...past, rung('c1', 7, 1, 'loss', 50, '2026-12-12T17:00:00Z', { course: 'Hour 1' })])).climb({});
  assert.match(burnt, /Low &amp; Slow burnt at hour 1<\/b>/);
});
