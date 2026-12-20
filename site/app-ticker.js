/* The live ticker under the header: today's posted plays from the box score, what each has and still needs.
   Loaded after first paint. Pure helpers are exported for the tests; the page gets KRTicker(context).mount(). */
(function (root) {
  'use strict';
  const STYLE = `/* The ticker: today's posted plays, live, under the header. Pauses on hover, focus or a tap on its label; still for reduced motion. */
.ticker { position: relative; z-index: 1; display: flex; align-items: stretch; height: 36px; background: #EEEEF2; border-bottom: 1px solid #D4D4DD; overflow: hidden; font: 600 15px/36px var(--font-body); }
.ticker[hidden] { display: none; }
.tk-label { flex: none; display: flex; align-items: center; gap: 6px; padding: 0 12px; border: 0; background: var(--kookd); color: #06121F; font: 700 13px/1 var(--font-display); letter-spacing: .12em; text-transform: uppercase; cursor: pointer; }
.tk-label:focus-visible { outline: 2px solid #06121F; outline-offset: -2px; }
.tk-pulse { width: 7px; height: 7px; border-radius: 50%; background: #06121F; animation: tk-pulse 1.6s ease-in-out infinite; }
.tk-window { flex: 1; min-width: 0; overflow: hidden; -webkit-mask-image: linear-gradient(90deg, transparent, #000 18px, #000 calc(100% - 24px), transparent); mask-image: linear-gradient(90deg, transparent, #000 18px, #000 calc(100% - 24px), transparent); }
.tk-track { display: flex; width: max-content; animation: tk-roll var(--tk-secs, 40s) linear infinite; }
.ticker:hover .tk-track, .ticker:focus-within .tk-track, .tk-paused .tk-track { animation-play-state: paused; }
.tk-run { display: flex; flex: none; }
.tk-item { display: inline-flex; align-items: center; gap: 10px; padding: 0 4px; color: #15151C; white-space: nowrap; text-decoration: none; }
.tk-item:hover { text-decoration: none; color: #000; }
.tk-part { color: #5A5A68; font-weight: 500; }
.tk-part::before { content: ''; display: inline-block; width: 4px; height: 4px; margin: 0 8px 3px 0; border-radius: 50%; background: currentColor; opacity: .6; }
.tk-part.tk-win { color: #17703F; }
.tk-part.tk-loss { color: #B4232F; }
.tk-note { color: var(--dim); }
.tk-pre { color: #15151C; }
.tk-sep { flex: none; width: 1px; margin: 9px 18px; background: #C4C4CE; }
.tk-tag { padding: 2px 6px; border-radius: 4px; font: 700 12px/1.25 var(--font-display); letter-spacing: .1em; text-transform: uppercase; background: #DCDCE4; color: #3A3A46; }
.tk-live .tk-tag { background: #15151C; color: #fff; }
.tk-live .tk-tag::before { content: ''; display: inline-block; width: 6px; height: 6px; margin: 0 5px 1px 0; border-radius: 50%; background: var(--burnt); animation: tk-pulse 1.6s ease-in-out infinite; }
.tk-win .tk-tag { background: #17703F; color: #fff; }
.tk-loss .tk-tag { background: #F8DADD; color: #9B1C27; }
.tk-part.tk-ahead { color: #15151C; }
.tk-part.tk-behind { color: #9B1C27; }
.tk-sizzle { animation: tk-sizzle 1.2s ease-out 3; }
@keyframes tk-roll { to { transform: translateX(-50%); } }
@keyframes tk-sizzle { 0% { box-shadow: inset 0 0 0 0 rgba(54, 179, 126, 0); } 30% { box-shadow: inset 0 0 0 2px var(--win), 0 0 18px rgba(54, 179, 126, .45); } 100% { box-shadow: inset 0 0 0 0 rgba(54, 179, 126, 0); } }
@media (prefers-reduced-motion: reduce) { .tk-window { overflow-x: auto; -webkit-mask-image: none; mask-image: none; } .tk-run[aria-hidden] { display: none; } }
@media (max-width: 600px) { .tk-label { padding: 0 9px; font-size: 12px; } .tk-label .tk-word { display: none; } }`;
  /* ---------- The ticker: our posted plays, live, with what each still needs. Facts only, from the box score. ---------- */
  const SUMMARY = {NFL:'football/nfl',CFB:'football/college-football',NBA:'basketball/nba',CBB:'basketball/mens-college-basketball'};
  const summaryUrl = gameId => {
    const m = /^(NFL|CFB|NBA|CBB)-(\d+)$/.exec(String(gameId || ''));
    return m ? `https://site.web.api.espn.com/apis/site/v2/sports/${SUMMARY[m[1]]}/summary?event=${m[2]}` : '';
  };
  const FOOT = {rec:['receiving','receptions'],recYds:['receiving','receivingYards'],rushYds:['rushing','rushingYards'],
    car:['rushing','rushingAttempts'],passYds:['passing','passingYards'],cmp:['passing','completions/passingAttempts',0],
    att:['passing','completions/passingAttempts',1]};
  const HOOP = {pts:['points'],reb:['rebounds'],ast:['assists'],fg3m:['threePointFieldGoalsMade-threePointFieldGoalsAttempted',0],
    pra:['points','rebounds','assists'],pa:['points','assists'],pr:['points','rebounds'],ra:['rebounds','assists']};
  const WORD = {rec:['catch','catches'],recYds:['yard','yards'],rushYds:['yard','yards'],passYds:['yard','yards'],car:['carry','carries'],
    cmp:['completion','completions'],att:['attempt','attempts'],pts:['point','points'],reb:['rebound','rebounds'],ast:['assist','assists'],
    fg3m:['three','threes'],pra:['PRA','PRA'],pa:['pts + ast','pts + ast'],pr:['pts + reb','pts + reb'],ra:['reb + ast','reb + ast']};
  const cell = (raw, part) => { const n = Number(String(raw ?? '').split(/[-/]/)[part || 0]); return Number.isFinite(n) ? n : null; };
  /* A player's live number. ESPN leaves a football player out of a category until he records one, so a player
     already in the box (or a started game) reads as zero; a basketball player must be listed. */
  function boxStat(summary, league, athleteId, market) {
    const teams = summary?.boxscore?.players || [], id = String(athleteId || '');
    if (!id || !teams.length) return null;
    const groups = teams.flatMap(t => t.statistics || []);
    const row = name => { for (const g of groups) if (!name || g.name === name) { const a = (g.athletes || []).find(x => String(x.athlete?.id) === id); if (a) return {g,a}; } return null; };
    if (['NFL','CFB'].includes(league)) {
      const spec = FOOT[market]; if (!spec) return null;
      const hit = row(spec[0]);
      if (!hit) return 0;
      const at = (hit.g.keys || []).indexOf(spec[1]);
      return at < 0 ? null : cell(hit.a.stats?.[at], spec[2]);
    }
    const spec = HOOP[market], hit = spec && row(null);
    if (!hit || !(hit.a.stats || []).length) return null;
    const keys = hit.g.keys || [], parts = spec.length === 2 && typeof spec[1] === 'number' ? [[spec[0],spec[1]]] : spec.map(k => [k,0]);
    let total = 0;
    for (const [k, part] of parts) { const at = keys.indexOf(k), v = at < 0 ? null : cell(hit.a.stats[at], part); if (v === null) return null; total += v; }
    return total;
  }
  function gameOf(summary) {
    const comp = summary?.header?.competitions?.[0]; if (!comp) return null;
    const type = comp.status?.type || {}, side = {};
    for (const c of comp.competitors || []) side[c.homeAway] = {score: c.score === '' || c.score == null ? null : Number(c.score), id: String(c.team?.id || c.id || ''), abbr: c.team?.abbreviation || ''};
    return {state: type.completed ? 'post' : type.state || 'pre', detail: type.shortDetail || '', home: side.home || {}, away: side.away || {}};
  }
  const NOT_IN = {in:'in', post:'post'};
  const plural = (n, market) => `${n} ${(WORD[market] || ['',''])[n === 1 ? 0 : 1]}`.trim();
  const clockOf = g => g && g.state === 'in' ? ` · ${String(g.detail).replace(' - ', ' ')}` : '';
  const whenOf = kickoff => { const t = Date.parse(kickoff || ''); return Number.isFinite(t) ? new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',hour:'numeric',minute:'2-digit'}).format(new Date(t)) + ' ET' : ''; };
  const titleOf = p => String(p.displayTitle || p.title || '').replace(/\b(OVER|UNDER)\b/g, w => w.toLowerCase());
  const RESULT = {win:'win',loss:'loss',push:'push',void:'push'};
  /* One prop: graded result first, then the live box score, then the start time. Tags carry the state, never emoji. */
  const TAG = {win:'Cooked', loss:'Burnt', push:'Push', live:'Live', pre:'Up next'};
  const item = (tone, text, tag = TAG[tone]) => ({tone, tag, text});
  function propLine(p, game, value) {
    const title = titleOf(p), done = RESULT[p.result];
    if (done) return item(done, title);
    if (!game || !NOT_IN[game.state]) return item('pre', `${title} · ${whenOf(p.kickoff)}`);
    if (value === null || value === undefined) return item('live', `${title}${clockOf(game)}`);
    const over = p.direction === 'over', line = Number(p.line), fin = game.state === 'post';
    if (over && value > line) return item('win', `${title} · ${plural(value, p.market)}${fin ? ' final' : ''}`);
    if (!over && value > line) return item('loss', `${title} · ${plural(value, p.market)}`);
    if (fin) return item(over ? 'loss' : 'win', `${title} · ${plural(value, p.market)} final`);
    const need = Math.floor(line - value) + 1, room = Math.ceil(line - value) - 1;
    return item('live', over ? `${title} · ${value} of ${value + need}, ${need} to go${clockOf(game)}`
      : `${title} · ${value} so far, ${room > 0 ? `${room} to spare` : 'none to spare'}${clockOf(game)}`);
  }
  /* One team leg (moneyline, spread or total) from the live score. */
  function legLine(leg, game) {
    const title = String(leg.title || '');
    if (!game || !NOT_IN[game.state] || game.home.score === null || game.away.score === null) return item('pre', `${title} ${whenOf(leg.kickoff)}`.trim());
    const fin = game.state === 'post', line = Number(leg.line) || 0;
    let margin, words;
    if (leg.market === 'total') {
      const sum = game.home.score + game.away.score; margin = leg.direction === 'under' ? line - sum : sum - line; words = `${sum} total`;
    } else {
      const us = game[leg.direction] || {}, them = game[leg.direction === 'home' ? 'away' : 'home'] || {}, diff = us.score - them.score;
      margin = leg.market === 'spread' ? diff + line : diff;
      words = diff === 0 ? 'tied' : `${diff > 0 ? 'up' : 'down'} ${Math.abs(diff)}`;
      if (leg.market === 'spread' && !fin) words += margin > 0 ? `, covering by ${margin}` : margin < 0 ? `, ${-margin} short` : ', right on the number';
    }
    const tone = fin ? (margin > 0 ? 'win' : margin === 0 ? 'push' : 'loss') : 'live';
    return {...item(tone, `${title} · ${words}${fin ? ' final' : clockOf(game)}`), ahead: !fin && margin > 0, behind: !fin && margin < 0};
  }
  /* Build every ticker item. picks: today's posted plays; games: Map gameId -> {game, summary}. */
  function tickerItems(picks, extra = {}, games = new Map()) {
    const items = [], at = id => games.get(String(id)) || {};
    for (const p of picks) {
      if ((p.legs || []).length) {
        const legs = p.legs.filter(l => l && l.title);
        const lines = legs.map(l => RESULT[l.result] ? item(RESULT[l.result], l.title) : legLine(l, at(l.gameId).game));
        const name = p.parlayType === 'ladder' ? `Low & Slow${extra.climb && extra.climb.step ? ` cook ${extra.climb.step}` : ''}` : p.parlayStyle === 'daily-double' ? 'Daily Double' : p.parlayStyle === 'double-dip' ? 'Double Dip' : p.community ? String(p.title || p.displayTitle || 'Ticket').split(' · ')[0] : `${legs.length}-leg parlay`;
        const price = Number(p.odds), odds = Number.isFinite(price) ? ` ${price > 0 ? '+' : ''}${price}` : '';
        const done = RESULT[p.result], hit = lines.filter(x => x.tone === 'win').length;
        const tone = done || (lines.some(x => x.tone === 'loss') ? 'loss' : lines.some(x => x.tone === 'live') ? 'live' : hit === lines.length && hit ? 'win' : 'pre');
        const text = done || lines.length === 1 ? `${name}${odds}` : `${name}${odds} · ${hit} of ${lines.length} in`;
        items.push({id:p.id, tone, tag: done === 'win' ? 'Cashed' : TAG[tone], text, parts: done ? [] : lines});
      } else if (p.athleteId) {
        const g = at(p.gameId);
        items.push({id:p.id, ...propLine(p, g.game, g.summary ? boxStat(g.summary, p.league, p.athleteId, p.market) : null)});
      }
    }
    const rank = {live:0, win:1, pre:2, push:3, loss:4};
    items.sort((a, b) => rank[a.tone] - rank[b.tone]);
    /* Low & Slow was run 7, one shot. An empty Climb after it is not a new cook. */
    if (extra.climb && Number(extra.climb.run) === 7 && extra.climb.riding > 0 && !picks.some(p => p.parlayType === 'ladder' && !p.result)) items.push(item('note', `$${Number(extra.climb.riding).toFixed(2)} on the smoker, cook ${extra.climb.step} · $50 to $1,000 by Christmas`, 'Low & Slow'));
    const s = extra.since;
    if (s && (s.wins || s.losses)) items.push(item('note', `${s.wins}-${s.losses}${s.pushes ? `-${s.pushes}` : ''}${Number.isFinite(s.units) ? `, ${s.units >= 0 ? '+' : ''}${s.units.toFixed(1)}u` : ''} since Nov 29 · every play graded in public`, 'Record'));
    const last = extra.last && extra.last.straights;
    if (!picks.length && last && (last.wins || last.losses)) items.unshift(item('note', `${last.wins}-${last.losses} on straight plays`, 'Last card'));
    return items;
  }
  /* ---------- Shake the Pan (owner, Dec 19): shake the phone, or tap, and one play already on today's card lands. ---------- */
  const PAN_STYLE = `.pan-strip { display: flex; align-items: center; gap: 14px; width: 100%; margin: 14px 0 0; padding: 12px 16px; border: 1px solid var(--line-strong); border-radius: var(--radius); background: var(--felt-raised); color: var(--chalk); text-align: left; cursor: pointer; font: 500 14px/1.35 var(--font-body); }
.pan-strip:hover { border-color: var(--kookd); }
.pan-strip svg { flex: none; width: 58px; height: 34px; }
.pan-strip b { display: block; color: var(--chalk); font: 700 21px/1.1 var(--font-display); }
.pan-strip span { color: var(--dim); }
.pan-box { width: min(440px, calc(100vw - 24px)); max-width: none; max-height: calc(100dvh - 24px); margin: auto; padding: 0; border: 1px solid var(--line-strong); border-radius: var(--radius-lg); background: var(--felt); color: var(--chalk); overflow: auto; }
.pan-box::backdrop { background: rgba(5, 5, 9, .78); }
.pan-in { padding: 18px; }
.pan-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.pan-head h2 { font: 700 28px/1 var(--font-display); }
.pan-x { width: 44px; height: 44px; margin: -8px -8px -8px 0; border: 0; background: none; color: var(--dim); font-size: 28px; line-height: 1; cursor: pointer; }
.pan-stage { height: 168px; display: grid; place-items: end center; overflow: hidden; }
.pan-stage svg { width: 270px; height: 160px; overflow: visible; }
.pan-body { transform-box: view-box; transform-origin: 200px 112px; }
.pan-slip { transform-box: fill-box; transform-origin: center; }
.pan-flip .pan-body { animation: pan-toss .9s ease-in-out; }
.pan-flip .pan-slip { animation: pan-fly .9s cubic-bezier(.3, .1, .5, 1); }
.pan-flip + .pan-plate { visibility: hidden; }
.pan-plate { min-height: 148px; }
.pan-plate .pk { margin: 0; }
.pan-said { min-height: 40px; margin: 12px 0; color: var(--dim); font-size: 14px; line-height: 1.4; }
.pan-box .btn { width: 100%; }
@keyframes pan-toss { 0%, 100% { transform: rotate(0); } 18% { transform: rotate(-9deg) translateY(8px); } 38% { transform: rotate(11deg) translateY(-12px); } 72% { transform: rotate(0); } 82% { transform: translateY(6px); } }
@keyframes pan-fly { 0%, 18% { transform: none; } 55% { transform: translateY(-62px) rotate(340deg); } 82%, 100% { transform: rotate(720deg); } }`;
  const PAN_ART = `<svg viewBox="0 0 270 160" aria-hidden="true"><g class="pan-body"><path d="M172 108 262 92q7-1 7 6t-7 8l-88 15z" fill="#8A8A96"/><path d="M8 100h168l-13 34q-4 10-15 10H36q-11 0-15-10z" fill="#5A5A68"/><ellipse cx="92" cy="100" rx="86" ry="15" fill="#D4D4DD"/><ellipse cx="92" cy="101" rx="78" ry="11" fill="#15151C"/></g><g class="pan-slip"><rect x="60" y="76" width="64" height="27" rx="4" fill="#F7F7F9"/><path d="M69 85h34M69 94h22" stroke="#5E9BD6" stroke-width="4" stroke-linecap="round"/><path d="m106 91 5 5 8-10" fill="none" stroke="#17703F" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></g></svg>`;
  /* A shake is three hard pushes inside a second, each back the other way, with gravity averaged out: walking (under
     half that force) or setting the phone down never counts. It then rests 1.4 s: one shake, one flip. */
  function shakeDetector(onShake, { force = 11, hits = 3, within = 1000, rest = 1400 } = {}) {
    let still = null, push = null, jolts = [], quietUntil = 0;
    return (reading, at) => {
      const now = reading && [reading.x, reading.y, reading.z];
      if (!now || !now.every(v => typeof v === 'number' && Number.isFinite(v))) return false;
      still = still ? still.map((v, i) => v * .95 + now[i] * .05) : now;
      const felt = now.map((v, i) => v - still[i]);
      if (at < quietUntil || Math.hypot(...felt) < force) return false;
      if (push && at - jolts[jolts.length - 1] <= within && felt.reduce((sum, v, i) => sum + v * push[i], 0) >= 0) return false;
      push = felt;
      jolts = jolts.filter(t => at - t <= within).concat(at);
      if (jolts.length < hits) return false;
      push = null; jolts = []; quietUntil = at + rest; onShake();
      return true;
    };
  }
  /* Any play but the one showing, unless it is the only one. */
  const nextPlay = (count, showing, random = Math.random) => {
    if (count < 2) return count - 1;
    const at = Math.floor(random() * (showing >= 0 && showing < count ? count - 1 : count));
    return showing >= 0 && showing < count && at >= showing ? at + 1 : at;
  };
  function shakeThePan() {
    let showing = -1, box = null, listening = null, timer = null, opened = 0;
    /* Only plays still open to bet, straight from the card on the page: the pan never shows anything we did not post. */
    const plays = () => [...document.querySelectorAll('#today-card .pk.is-open')];
    const stop = () => { opened += 1; if (listening) window.removeEventListener('devicemotion', listening); listening = null; };
    const flip = () => {
      const list = plays(), stage = box.querySelector('.pan-stage'), plate = box.querySelector('.pan-plate');
      if (!list.length) { plate.textContent = 'The pan is empty. Every play on today’s card has started.'; return; }
      showing = nextPlay(list.length, showing);
      const card = list[showing].cloneNode(true);
      card.querySelectorAll('.pk-body, .pk-now').forEach(x => x.remove());
      const why = list[showing].querySelector('.pk-why');
      if (why) card.querySelector('.pk-main').insertAdjacentHTML('afterend', `<div class="pk-body">${why.outerHTML}</div>`);
      stage.classList.remove('pan-flip'); void stage.offsetWidth; stage.classList.add('pan-flip');
      plate.replaceChildren(card);
      clearTimeout(timer);
      timer = setTimeout(() => { stage.classList.remove('pan-flip'); box.querySelector('.pan-landed').textContent = card.getAttribute('aria-label') || ''; try { navigator.vibrate?.(45); } catch (_) { /* no buzz here */ } },
        matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 900);
    };
    /* iPhone asks for motion access and only listens to a tap, so this is called straight from the click. */
    const motion = () => {
      const Motion = window.DeviceMotionEvent;
      if (!Motion || !matchMedia('(pointer: coarse)').matches) return Promise.resolve(false);
      if (typeof Motion.requestPermission !== 'function') return Promise.resolve(true);
      try { return Motion.requestPermission().then(x => x === 'granted', () => false); } catch (_) { return Promise.resolve(false); }
    };
    const open = async () => {
      const allowed = motion();
      if (!box) {
        box = document.createElement('dialog');
        box.className = 'pan-box'; box.setAttribute('aria-labelledby', 'pan-h');
        box.innerHTML = `<div class="pan-in"><div class="pan-head"><h2 id="pan-h">Shake the Pan</h2><button class="pan-x" type="button" aria-label="Close">×</button></div><div class="pan-stage">${PAN_ART}</div><div class="pan-plate"></div><p class="sr pan-landed" role="status"></p><p class="pan-said"></p><button class="btn primary pan-again" type="button">Flip it again</button></div>`;
        box.addEventListener('click', e => { if (e.target === box || e.target.closest('.pan-x, a[href^="#"]')) box.close(); else if (e.target.closest('.pan-again')) flip(); });
        box.addEventListener('close', stop);
        document.body.append(box);
      }
      showing = -1;
      const said = box.querySelector('.pan-said'), rule = 'It lands at random on a play already on my card. 21+ only.';
      said.textContent = rule;
      box.showModal(); flip();
      const mine = opened;
      if (await allowed && box.open && mine === opened) {
        const feel = shakeDetector(flip);
        listening = e => feel(e.accelerationIncludingGravity, Date.now());
        window.addEventListener('devicemotion', listening);
        said.textContent = `Shake your phone to flip it. ${rule}`;
      }
    };
    const place = () => {
      const card = document.getElementById('today-card'), strip = document.getElementById('pan-strip'), ready = card && plays().length > 0;
      if (!ready) { if (strip) strip.remove(); return; }
      if (strip && strip.previousElementSibling === card) return;
      if (strip) strip.remove();
      const button = document.createElement('button');
      button.id = 'pan-strip'; button.className = 'pan-strip'; button.type = 'button';
      button.innerHTML = `${PAN_ART}<span><b>Shake the Pan</b>Can’t decide? Flip one off my card.</span>`;
      button.addEventListener('click', open);
      card.insertAdjacentElement('afterend', button);
    };
    const view = document.getElementById('view');
    if (!view || typeof HTMLDialogElement === 'undefined') return;
    document.head.insertAdjacentHTML('beforeend', `<style id="pan-styles">${PAN_STYLE}</style>`);
    window.addEventListener('hashchange', () => { if (box && box.open) box.close(); });
    new MutationObserver(place).observe(view, { childList: true, subtree: true });
    place();
  }
  const api = {summaryUrl, boxStat, gameOf, propLine, legLine, tickerItems, shakeDetector, nextPlay};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.KRTicker = function ({ C, esc, get, maybe, etDay }) {
    /* ---------- The ticker: today's posted plays, live, with what each still needs (box scores from ESPN). ---------- */
    const tick = { summaries: new Map(), html: '', start: 0, cooked: new Set(), busy: false };
    const tickSummary = async id => {
      const old = tick.summaries.get(id);
      if (old && (old.game?.state === 'post' || Date.now() - old.at < 45000)) return;
      const url = summaryUrl(id); if (!url) return;
      const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), 6500);
      try {
        const r = await fetch(url, { cache: 'no-store', signal: ctl.signal });
        if (!r.ok) throw new Error('unavailable');
        const summary = await r.json();
        tick.summaries.set(id, { summary, game: gameOf(summary), at: Date.now() });
      } catch (_) { if (old) old.at = Date.now(); } finally { clearTimeout(timer); }
    };
    const tickerPicks = today => {
      const day = etDay(), ladder = C.theLadder(today.picks || []);
      const shown = p => p && p.status !== 'withdrawn' && !/santa/i.test(p.id || '') && !/^Pulled before posting:/.test(p.entryNote || '')
        && (p.community ? p.posted === true && (p.legs || []).some(l => l && l.title) : C.countsPublic(p));
      const rows = (today.picks || []).filter(p => shown(p) && C.dayOf(p.kickoff) === day);
      if (ladder.open && shown(ladder.open) && !rows.includes(ladder.open)) rows.push(ladder.open);
      return rows;
    };
    async function updateTicker() {
      const bar = document.getElementById('ticker');
      if (!bar || tick.busy || document.hidden) return;
      tick.busy = true;
      try {
        const [today, hero] = await Promise.all([get('app/today.json'), maybe('app/today-hero.json')]);
        const now = Date.now(), picks = tickerPicks(today || {});
        const starts = picks.flatMap(p => (p.legs || []).length ? p.legs.filter(l => l && l.gameId).map(l => [l.gameId, l.kickoff || p.kickoff]) : [[p.gameId, p.kickoff]]);
        const ids = new Set(starts.filter(([id, at]) => id && Date.parse(at) <= now + 600000).map(([id]) => String(id)));
        await Promise.all([...ids].map(tickSummary));
        const h = hero || {}, items = tickerItems(picks, { climb: h.climb, since: (h.since || {}).ALL, last: (h.last || {}).ALL }, tick.summaries);
        if (!items.length) { bar.hidden = true; return; }
        const fresh = items.filter(i => i.tone === 'win' && i.id && !tick.cooked.has(i.id));
        const first = !tick.html;
        fresh.forEach(i => tick.cooked.add(i.id));
        const part = x => `<span class="tk-part tk-${esc(x.tone)}${x.ahead ? ' tk-ahead' : x.behind ? ' tk-behind' : ''}">${esc(x.text)}</span>`;
        const one = items.map(i => `<a class="tk-item tk-${esc(i.tone)}" href="${i.id ? `#pick/${esc(encodeURIComponent(i.id))}` : '#record'}" tabindex="-1"><b class="tk-tag">${esc(i.tag)}</b>${esc(i.text)}${(i.parts || []).map(part).join('')}</a>`).join('<span class="tk-sep" aria-hidden="true"></span>');
        if (one === tick.html) return;
        tick.html = one;
        const track = bar.querySelector('.tk-track'), list = bar.querySelector('.tk-list');
        list.innerHTML = items.map(i => `<li>${esc(`${i.tag}: ` + [i.text, ...(i.parts || []).map(x => x.text)].join(' · '))}</li>`).join('');
        track.innerHTML = `<div class="tk-run">${one}<span class="tk-sep" aria-hidden="true"></span></div><div class="tk-run" aria-hidden="true">${one}<span class="tk-sep"></span></div>`;
        bar.hidden = false;
        const width = track.firstElementChild.scrollWidth, secs = Math.max(20, width / 55);
        if (!tick.start) tick.start = now;
        track.style.setProperty('--tk-secs', `${secs}s`);
        track.style.animationDelay = `-${((now - tick.start) / 1000) % secs}s`;
        if (fresh.length && !first) { bar.classList.remove('tk-sizzle'); void bar.offsetWidth; bar.classList.add('tk-sizzle'); }
      } catch (_) { /* the ticker is extra: a failed refresh keeps what is showing */ } finally { tick.busy = false; }
    }
    function mount() {
      if (!document.getElementById('ticker-styles')) document.head.insertAdjacentHTML('beforeend', `<style id="ticker-styles">${STYLE}</style>`);
      const top = document.querySelector('.top');
      if (!top || document.getElementById('ticker')) return;
      const bar = document.createElement('section');
      bar.id = 'ticker'; bar.className = 'ticker'; bar.hidden = true; bar.setAttribute('aria-label', 'Live: our plays right now');
      bar.innerHTML = `<button class="tk-label" type="button" aria-pressed="false" title="Pause or play the ticker"><span class="tk-pulse" aria-hidden="true"></span>On the pass</button><div class="tk-window"><div class="tk-track"></div></div><ul class="sr tk-list"></ul>`;
      bar.querySelector('.tk-label').addEventListener('click', e => { const on = bar.classList.toggle('tk-paused'); e.currentTarget.setAttribute('aria-pressed', String(on)); });
      top.insertAdjacentElement('afterend', bar);
      updateTicker();
      try { shakeThePan(); } catch (_) { /* a toy never takes the ticker down */ }
      setInterval(updateTicker, 30000);
      document.addEventListener('visibilitychange', () => { if (!document.hidden) updateTicker(); });
    }
    return { mount };
  };
})(typeof self !== 'undefined' ? self : globalThis);
