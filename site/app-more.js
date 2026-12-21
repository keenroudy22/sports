'use strict';
/* Lazily loaded secondary pages. app.js supplies the shared, already-tested view helpers. */
(function (root, factory) {
  root.KRMore = factory;
})(typeof globalThis !== 'undefined' ? globalThis : this, function (ctx) {
  const { C, P, state, esc, head, section, empty, seg, segLinks, FOOTBALL, LEAGUE_NAME, maybe, get,
    indexGames, whenShort, dayLabel, bookLabel, ago, niceTitle, allPicks, lineData,
    oddsText, units, wl, rate, receipt, climbRow, cumulativeUnits, clvSummary, ticketRows, ticketSummary, arbFor, arbSummary, officialKey, isNum, inLeague,
    pickVM } = ctx;
  const { rail, slip, etDay } = ctx;
  const CALENDAR_CSS = `.cl-hero { margin: 6px 0 16px; padding: 16px; border: 1px solid var(--line-strong); border-radius: var(--radius-lg); background: linear-gradient(150deg, rgba(94, 155, 214,.16), rgba(14, 14, 20,.95)); } .cl-status { margin: 0; font-size: 17px; line-height: 1.35; } .cl-sub { margin: 4px 0 14px; color: var(--dim); font-size: 14px; } .cl-track { position: relative; padding: 4px 0 26px; } .cl-rail { position: relative; height: 14px; border-radius: 99px; background: var(--line); overflow: visible; } .cl-fill { display: block; height: 100%; border-radius: 99px; background: linear-gradient(90deg, var(--kookd), #9CC4EC); } .cl-now { position: absolute; top: -4px; width: 22px; height: 22px; margin-left: -11px; border-radius: 50%; background: var(--chalk); box-shadow: 0 0 0 4px var(--kookd); } .cl-stops { position: relative; height: 18px; margin-top: 6px; font: 700 13px/1 var(--font-display); color: var(--dim); letter-spacing: .04em; } .cl-stops span { position: absolute; transform: translateX(-50%); white-space: nowrap; } .cl-stops span.first { transform: none; } .cl-stops span.last { transform: translateX(-100%); color: var(--chalk); } .cl-best { margin: 0; font-size: 14px; color: var(--dim); } .cl-best b { color: var(--kookd); font: 700 18px/1 var(--font-display); } .cl-ledger { margin: -6px 0 14px; font-size: 13px; color: var(--dim); } .cl-ledger b { color: var(--chalk); font-weight: 600; white-space: nowrap; } .cl-how { margin-bottom: 6px; } .cl-run { border: 1px solid var(--line); border-radius: var(--radius); background: var(--felt); margin: 0 0 10px; } .cl-run > summary { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 4px 10px; align-items: center; padding: 12px 14px; cursor: pointer; list-style: none; } .cl-run > summary::-webkit-details-marker { display: none; } .cl-run > summary b { font: 700 18px/1.1 var(--font-display); } .cl-story { grid-column: 1 / -1; color: var(--dim); font-size: 13px; } .cl-run .receipts { padding: 0 10px 10px; } .cl-dots { display: inline-flex; gap: 4px; } .cl-dot { display: inline-grid; place-items: center; width: 22px; height: 22px; border-radius: 50%; font-size: 13px; font-weight: 700; } .cl-dot.hit { background: var(--win); color: var(--win-ink); } .cl-dot.miss { background: var(--burnt-soft); color: var(--burnt-text); border: 1px solid rgba(242,65,78,.5); } .cl-dot.push { background: var(--line); color: var(--dim); } .since { margin: 4px 0 16px; padding: 12px 14px; border: 1px solid var(--line-strong); border-radius: var(--radius); background: var(--kookd-soft); } .split { margin-bottom: 12px; } .split table.t th { white-space: normal; } .split table.t th:first-child { width: 44%; }
.since-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(96px, 1fr)); gap: 10px; margin: 6px 0 8px; } .since-row small { display: block; font-size: 12px; color: var(--dim); } .since-row b { display: block; font: 700 26px/1.1 var(--font-display); } .since-row span { display: block; font-size: 13px; color: var(--dim); } .since-row span.green { color: var(--kookd); font-weight: 700; } .since-row span.red { color: var(--burnt-text); font-weight: 700; } /* The results calendar (owner, Oct 7, item 27). Ink on every fill; a number or word beside every colour. */
.cal { margin: 0 0 22px; scroll-margin-top: 64px; }
.cal:focus { outline: none; }
.cal-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 10px; }
.cal-head h2 { font: 700 26px/1 var(--font-display); }
.cal-nav { display: flex; gap: 6px; }
.cal-nav button { width: 44px; height: 44px; border-radius: 12px; border: 1px solid var(--line-strong); background: var(--felt); color: var(--chalk); font-size: 20px; cursor: pointer; }
.cal-nav button:disabled { opacity: .35; cursor: default; }
.cal-ctl { display: flex; flex-wrap: wrap; gap: 8px 10px; align-items: center; margin-bottom: 12px; }
.cal-tot { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; margin-bottom: 12px; }
.cal-tot div { background: var(--felt); border: 1px solid var(--line); border-radius: var(--radius-sm); padding: 8px 9px; min-width: 0; }
.cal-tot small { display: block; font: 500 11px/1.2 var(--font-body); color: var(--dim); letter-spacing: .04em; text-transform: uppercase; }
.cal-tot b { display: block; margin-top: 2px; font: 700 20px/1.1 var(--font-display); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cal-tot span { display: block; font: 500 12px/1.25 var(--font-body); color: var(--dim); }
.cal-dow, .cal-grid { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 3px; }
.cal-dow { font: 700 11px/1 var(--font-display); letter-spacing: .08em; color: var(--dim); text-align: center; text-transform: uppercase; margin-bottom: 4px; }
.cal-day { position: relative; min-height: 50px; border-radius: 8px; border: 1px solid var(--line); background: var(--felt); color: var(--chalk); padding: 4px 3px; margin: 0; display: grid; align-content: start; justify-items: start; gap: 2px; text-align: left; font-family: var(--font-display); }
button.cal-day { cursor: pointer; }
.cal-day .d { font: 700 12px/1 var(--font-display); }
.cal-day .n { font: 700 16px/1 var(--font-display); letter-spacing: -.01em; }
.cal-day small { font: 600 11px/1 var(--font-body); white-space: nowrap; letter-spacing: -.02em; }
.cal-day.pos { background: var(--win); color: var(--win-ink); border-color: var(--win); }
.cal-day.neg { background: var(--burnt); color: var(--burnt-ink); border-color: var(--burnt); }
.cal-day.zero { background: var(--void); color: var(--ticket-ink); border-color: var(--void); }
.cal-day.none { background: transparent; color: var(--dim); border-color: var(--line); }
.cal-day.today { box-shadow: inset 0 0 0 2px var(--chalk); }
.cal-day.open::after { content: ''; position: absolute; right: 5px; top: 5px; width: 8px; height: 8px; border-radius: 50%; border: 2px solid currentColor; }
.cal-day[aria-pressed="true"] { outline: 3px solid var(--kookd); outline-offset: 1px; }
.cal-day.pos[aria-pressed="true"] { outline-color: var(--chalk); }
.cal-legend { margin-top: 8px; font: 500 13px/1.4 var(--font-body); color: var(--dim); }
.cal-slips { margin-top: 16px; }
.cal-slips .kt-slips { padding-left: 0; }
.cal-card { display: inline-flex; align-items: center; min-height: var(--tap); margin: -8px 0 6px; font: 600 14px/1 var(--font-body); }
@media (min-width: 1140px) { .cal-dow, .cal-grid { grid-template-columns: repeat(7, 92px); justify-content: start; gap: 6px; } .cal-day { aspect-ratio: 1; } .cal-day .n { font-size: 24px; } .cal-day small { font-size: 12px; } .cal-tot { grid-template-columns: repeat(5, minmax(0, 1fr)); } } .ww-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin: 0 0 14px; } .ww-card { padding: 12px 14px; border: 1px solid var(--line-strong); border-radius: var(--radius); background: var(--felt); } .ww-card.up { box-shadow: inset 3px 0 0 var(--win); } .ww-card.down { box-shadow: inset 3px 0 0 var(--burnt); } .ww-card.hot { box-shadow: inset 3px 0 0 var(--kookd); } .ww-card small { display: block; color: var(--dim); font: 700 12px/1 var(--font-body); text-transform: uppercase; letter-spacing: .07em; } .ww-card b { display: block; margin: 6px 0 4px; font: 700 18px/1.15 var(--font-display); } .ww-card span { display: block; color: var(--dim); font-size: 13px; } .ww-card .ww-big { margin-bottom: 2px; font: 700 26px/1 var(--font-display); font-variant-numeric: tabular-nums; } .ww-card .ww-big.green { color: var(--win); } .ww-card .ww-big.red { color: var(--burnt-text); } .ww-block { margin: 0 0 14px; padding: 2px 14px 4px; border: 1px solid var(--line); border-radius: var(--radius); background: var(--felt); } .ww-h { margin: 12px 0 2px; color: var(--dim); font: 700 12px/1 var(--font-body); text-transform: uppercase; letter-spacing: .08em; } .ww-row { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 8px 12px; padding: 11px 0; border-top: 1px solid var(--line); } .ww-h + .ww-row { border-top: 0; } .ww-name b { display: block; font-size: 15px; } .ww-name > span { font-size: 13px; color: var(--dim); font-variant-numeric: tabular-nums; } .ww-since { white-space: nowrap; } .ww-u { align-self: center; font: 700 19px/1 var(--font-display); font-variant-numeric: tabular-nums; } .ww-bar { position: relative; align-self: center; height: 6px; border-radius: 3px; background: var(--line); } .ww-bar::after { content: ''; position: absolute; left: 50%; top: -3px; bottom: -3px; width: 1px; background: var(--line-strong); } .ww-bar i { position: absolute; top: 0; bottom: 0; border-radius: 3px; } .ww-bar i.pos { left: 50%; background: var(--win); } .ww-bar i.neg { right: 50%; background: var(--burnt); } .ww-form { display: flex; gap: 3px; align-self: center; justify-content: flex-end; } .ww-form i { width: 9px; height: 9px; border-radius: 2px; background: var(--push); } .ww-form i.w { background: var(--win); } .ww-form i.l { background: var(--burnt); }`;
  if (typeof document !== 'undefined' && document.head && document.createElement && !(document.getElementById && document.getElementById('kr-calendar-css'))) {
    const style = document.createElement('style'); style.id = 'kr-calendar-css'; style.textContent = CALENDAR_CSS; document.head.appendChild(style);
  }
  /* Record and More helpers, here since the 2026-10-07 Today restore so the first-load shell stays in budget. */
  const unitsChart = (points, range = null) => {
    if (points.length < 2) return '';
    const w = 600, h = 170, pad = 22, padL = 40;
    const vals = points.map(p => p.units);
    const lo = Math.min(0, ...vals), hi = Math.max(0, ...vals);
    const span = hi - lo || 1;
    const x = i => padL + (w - padL - pad) * i / (points.length - 1);
    const y = v => pad + (h - 2 * pad) * (hi - v) / span;
    const path = points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(p.units).toFixed(1)}`).join(' ');
    const end = points[points.length - 1].units;
    const inRange = range ? points.map((p, i) => [C.dayOf(p.at), i]).filter(([d]) => d && d >= range.from && d <= range.to).map(([, i]) => i) : [];
    const band = inRange.length ? `<rect x="${(x(inRange[0]) - 6).toFixed(1)}" y="0" width="${(x(inRange[inRange.length - 1]) - x(inRange[0]) + 12).toFixed(1)}" height="${h}" fill="rgba(242, 247, 244, .08)" rx="6"><title>${esc(range.label || 'This month')}</title></rect>` : '';
    return `<svg class="units-chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="Units over the season, ending at ${units(end)}${inRange.length ? `; ${esc(range.label || 'this month')} highlighted` : ''}">${band}<line x1="${padL}" x2="${w - pad}" y1="${y(0).toFixed(1)}" y2="${y(0).toFixed(1)}" stroke="#4A3F6B" stroke-dasharray="4 4"/><path d="${path}" fill="none" stroke="${end < 0 ? '#FF6B75' : '#36B37E'}" stroke-width="3" stroke-linejoin="round"/><circle cx="${x(points.length - 1).toFixed(1)}" cy="${y(end).toFixed(1)}" r="5" fill="${end < 0 ? '#FF6B75' : '#36B37E'}"/><text x="${(x(points.length - 1) - 6).toFixed(1)}" y="${(y(end) - 10).toFixed(1)}" text-anchor="end" fill="#F5F5F7" font-size="14" font-family="DM Sans, sans-serif">${esc(units(end))}</text><text x="4" y="${(y(0) + 4).toFixed(1)}" fill="#A8A8B8" font-size="12" font-family="DM Sans, sans-serif">0u</text></svg>`;
  };
  const postedChanceResults = picks => {
    const buckets = new Map();
    for (const pick of picks) {
      const saved = pick.probabilityAtPublication;
      if (saved?.calibrated !== true || !isNum(saved.chance) || saved.chance <= 0 || saved.chance >= 1
          || !['win', 'loss'].includes(pick.result)) continue;
      const bucket = Math.floor(saved.chance * 10) * 10;
      const counts = buckets.get(bucket) || { wins: 0, plays: 0, sum: 0 };
      counts.wins += Number(pick.result === 'win');
      counts.plays++;
      counts.sum += saved.chance;
      buckets.set(bucket, counts);
    }
    if (!buckets.size) return '';
    const pct = value => `${(100 * value).toFixed(1)}%`;
    return `<details class="more-box" style="margin-top:12px"><summary>Posted win chances vs results</summary>
      <p class="small muted">Uses the estimates saved when picks were published. The sample counts wins and losses. Small samples can swing widely.</p>
      <div class="table-wrap"><table class="t"><thead><tr><th scope="col">Posted chance</th><th scope="col" class="n">Average estimate</th><th scope="col" class="n">Actual wins</th></tr></thead><tbody>
      ${[...buckets].sort(([a], [b]) => a - b).map(([low, counts]) => `<tr><th scope="row">${low}–&lt;${low + 10}%</th><td class="n">${pct(counts.sum / counts.plays)}</td><td class="n">${counts.wins}/${counts.plays} · ${pct(counts.wins / counts.plays)}</td></tr>`).join('')}
      </tbody></table></div></details>`;
  };
  const weekLabel = w => { const d = new Date(w + 'T12:00:00'); const e = new Date(d); e.setDate(d.getDate() + 6);
    return `${d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })} to ${e.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}`; };
  const MODEL_NAME = { 'v2.0': 'Our model', v1: 'First model', 'v1 replay': 'First model replay' };
  const rec3 = r => r ? `${r[0]}–${r[1]}${r[2] ? '–' + r[2] : ''}` : '–';
  /* ---------- the results calendar (owner, Oct 7, item 27) ----------
     Browser-side from record.json. All posted straight plays are the default daily truth, while Best bets retain
     their own official headline count. Fun tickets and the Climb remain separate ledgers. Days are keyed by the
     Eastern kickoff date, and every unit total uses the stake and price that were actually posted. */
  const CARD_PATH = /^data\/cards\/[\w.-]+\.png$/;
  /* Results filters (owner, Dec 4): straights open first, and every other kind of bet has its own tab. [ledger, tab, name] */
  const LEDGERS = [['best', 'official', 'Straights'], ['chef', 'chef', 'Chef’s Picks'], ['double', 'double', 'Daily Doubles'], ['fun', 'fun', 'Parlays'], ['all', 'all', 'All']];
  const straightOnly = ledger => ledger === 'best' || ledger === 'chef';
  const RESULTS = ['win', 'loss', 'push', 'void'];
  const cal = {
    dayKey: p => C.dayOf(p.kickoff || p.publishedAt),
    /* The Climb is a dollar story with its own page, so no ledger here counts it. */
    ledgerRows: (picks, ledger) => picks.filter(p => !C.isUnpricedImport(p) && C.countsPublic(p) && !C.isLadder(p) && (ledger === 'all'
      || (C.isParlay(p) ? ledger === (p.parlayStyle === 'daily-double' ? 'double' : 'fun')
        : C.isHeadline(p) && (ledger === 'best' || (ledger === 'chef' && Boolean(p.dailyChefDay)))))),
    headlineUnits: p => C.recordBreakdown([p]).captured.units,
    postedUnits: p => p.priceAssumed || C.isUnpricedImport(p) ? null : C.unitsFor(p),
    stats: (rows, ledger) => {
      const settled = rows.filter(p => RESULTS.includes(p.result));
      const br = straightOnly(ledger) ? C.recordBreakdown(settled) : null;
      const full = br ? br.all : C.summaryOf(settled);
      const priced = br ? br.captured : C.summaryOf(settled.filter(p => !p.priceAssumed && !C.isUnpricedImport(p)));
      /* Voids stay out of the P, as the Record headline counts them; the legend says how many there were. */
      return { wins: full.wins, losses: full.losses, pushes: full.pushes, voids: full.voids, plays: settled.length, open: rows.length - settled.length,
        net: priced.units ?? 0, priced: priced.priced, credits: br ? br.credits : 0,
        assumed: br ? br.assumed.wins + br.assumed.losses + br.assumed.pushes : settled.filter(p => p.priceAssumed || C.isUnpricedImport(p)).length };
    },
    month: (picks, ym, ledger = 'best', league = 'ALL') => {
      const rows = cal.ledgerRows(picks, ledger).filter(p => league === 'ALL' || p.league === league);
      const byDay = new Map();
      rows.forEach(p => { const d = cal.dayKey(p); if (d && d.startsWith(ym)) { if (!byDay.has(d)) byDay.set(d, []); byDay.get(d).push(p); } });
      const days = new Map([...byDay].sort().map(([d, list]) => [d, { ...cal.stats(list, ledger), rows: list }]));
      const inMonth = [...byDay.values()].flat();
      const totals = cal.stats(inMonth, ledger);
      const graded = [...days].filter(([, s]) => s.plays);
      const best = graded.length ? graded.reduce((a, b) => b[1].net > a[1].net ? b : a) : null;
      const worst = graded.length ? graded.reduce((a, b) => b[1].net < a[1].net ? b : a) : null;
      /* Per play divides by the plays that carry units; a Week 1 assumed-price play counts in W-L, not here. */
      return { ym, ledger, league, days, totals: { ...totals, perPlay: totals.priced ? totals.net / totals.priced : null,
        best: best && best[1].net > 0 ? { day: best[0], net: best[1].net } : null, worst: worst && worst[1].net < 0 ? { day: worst[0], net: worst[1].net } : null } };
    },
    grid: ym => { const [y, m] = ym.split('-').map(Number); const first = new Date(Date.UTC(y, m - 1, 1));
      return { offset: (first.getUTCDay() + 6) % 7, days: new Date(Date.UTC(y, m, 0)).getUTCDate() }; },
    shift: (ym, by) => { const [y, m] = ym.split('-').map(Number); const d = new Date(Date.UTC(y, m - 1 + by, 1)); return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}`; },
    label: ym => new Intl.DateTimeFormat('en-US', { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${ym}-15T12:00:00Z`)),
  };
  /* A small loss never reads as −0.0 beside a red fill: under a tenth of a unit the cell shows two decimals. */
  const calShort = n => `${n > 0 ? '+' : n < 0 ? '−' : ''}${Math.abs(n).toFixed(n && Math.abs(n) < 0.1 ? 2 : 1)}`;
  const calDate = d => new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }).format(new Date(`${d}T12:00:00Z`));
  const calendar = (every, ledger) => {
    const c = state.record.cal || (state.record.cal = { month: null, league: 'ALL', day: null });
    const now = etDay(), current = now.slice(0, 7);
    const ym = /^\d{4}-\d{2}$/.test(c.month || '') && c.month <= current ? c.month : current;
    const leagues = ['ALL', 'NFL', 'CFB', ...[...new Set(every.filter(p => !C.isUnpricedImport(p)).map(p => p.league))].filter(l => l && !['NFL', 'CFB'].includes(l)).sort()];
    /* The header's sport wins: its pick filters the whole Record page; the chips appear only when it shows every sport. */
    const league = state.league !== 'ALL' ? state.league : leagues.includes(c.league) ? c.league : 'ALL';
    const m = cal.month(every, ym, ledger, league);
    const { offset, days } = cal.grid(ym);
    const t = m.totals;
    const wl = `${t.wins}–${t.losses}${t.pushes ? `–${t.pushes}` : ''}`;
    const cells = [];
    for (let i = 0; i < offset; i++) cells.push('<span class="cal-pad" aria-hidden="true"></span>');
    for (let d = 1; d <= days; d++) {
      const key = `${ym}-${String(d).padStart(2, '0')}`;
      const s = m.days.get(key);
      const today = key === now ? ' today' : '';
      if (!s) { cells.push(`<span class="cal-day none${today}"><span class="d">${d}</span></span>`); continue; }
      const tone = !s.plays ? 'none' : s.net > 0 ? 'pos' : s.net < 0 ? 'neg' : 'zero';
      const label = s.plays ? `${calDate(key)}: ${s.wins}-${s.losses}${s.pushes ? `-${s.pushes}` : ''}, ${units(s.net)}${s.open ? `, ${s.open} open` : ''}` : `${calDate(key)}: ${s.open} open, nothing graded yet`;
      cells.push(`<button type="button" class="cal-day ${tone}${today}${s.open ? ' open' : ''}" data-set="rcal:day=${key}" aria-pressed="${c.day === key}" aria-label="${esc(label)}"><span class="d">${d}</span>${s.plays ? `<b class="n num">${esc(calShort(s.net))}</b><small>${s.wins}-${s.losses}${s.pushes ? `-${s.pushes}` : ''}</small>` : '<small>open</small>'}</button>`);
    }
    const picked = c.day && m.days.get(c.day);
    const slips = !picked ? '' : `<div class="cal-slips" id="cal-day"><p class="eyebrow" style="margin-bottom:8px">${esc(calDate(c.day))} · ${esc(`${picked.wins}-${picked.losses}${picked.pushes ? `-${picked.pushes}` : ''}`)} · ${esc(units(picked.net))}</p>
      <div class="kt-slips">${picked.rows.map(p => `${slip(p, { spike: true })}${CARD_PATH.test(p.card || '') ? `<a class="cal-card" href="${esc(p.card)}" target="_blank" rel="noopener">See the card ↗</a>` : ''}`).join('')}</div></div>`;
    const assumedNote = t.assumed ? '<p class="cal-legend">Week 1 at an assumed −115: those plays count in W–L and stay out of the units and Per play.</p>' : '';
    const voidNote = t.voids ? `<p class="cal-legend">${t.voids === 1 ? 'One void play' : `${t.voids} void plays`} this month: not counted in W–L or units.</p>` : '';
    const points = cumulativeUnits(cal.ledgerRows(every, ledger).filter(p => league === 'ALL' || p.league === league), straightOnly(ledger) ? cal.headlineUnits : cal.postedUnits, !straightOnly(ledger));
    const line = points.length > 1 ? `<div class="card" style="margin-top:14px">${unitsChart(points, { from: `${ym}-01`, to: `${ym}-31`, label: cal.label(ym) })}<p class="chart-cap">Cumulative units at posted prices${league !== 'ALL' ? ` · ${esc(LEAGUE_NAME[league])}` : ''}; ${esc(cal.label(ym))} is the lighter band.</p></div>` : '';
    const per = t.perPlay == null ? '–' : `${t.perPlay > 0 ? '+' : t.perPlay < 0 ? '−' : ''}${Math.abs(t.perPlay).toFixed(2)}u`;
    return `<section class="cal" id="calendar" aria-labelledby="cal-h">
      <div class="cal-head"><h2 id="cal-h">${esc(cal.label(ym))}</h2><div class="cal-nav"><button type="button" data-set="rcal:month=${cal.shift(ym, -1)}" aria-label="Previous month">‹</button><button type="button" data-set="rcal:month=${cal.shift(ym, 1)}" aria-label="Next month"${ym >= current ? ' disabled' : ''}>›</button></div></div>
      <div class="cal-ctl">${state.league === 'ALL' ? `<div class="chips" role="group" aria-label="League">${leagues.map(l => `<button type="button" class="chip" data-set="rcal:league=${l}" aria-pressed="${l === league}">${esc(l === 'ALL' ? 'All' : l)}</button>`).join('')}</div>` : `<span class="small muted">${esc(LEAGUE_NAME[league] || league)} only · pick All sports above for every league</span>`}</div>
      <div class="cal-tot"><div><small>Record</small><b class="num">${esc(wl)}</b><span>${t.plays ? `${t.plays} graded` : 'nothing graded'}${t.open ? ` · ${t.open} open` : ''}</span></div>
        <div><small>Net</small><b class="num ${t.net > 0 ? 'green' : t.net < 0 ? 'red' : ''}">${esc(t.priced ? units(t.net) : '–')}</b><span>at posted prices</span></div>
        <div><small>Per play</small><b class="num">${esc(t.priced ? per : '–')}</b><span>net ÷ priced plays</span></div>
        <div><small>Best day</small><b class="num green">${t.best ? esc(units(t.best.net)) : '–'}</b><span>${t.best ? esc(calDate(t.best.day)) : 'none yet'}</span></div>
        <div><small>Worst day</small><b class="num red">${t.worst ? esc(units(t.worst.net)) : '–'}</b><span>${t.worst ? esc(calDate(t.worst.day)) : 'none'}</span></div></div>
      <div class="cal-dow" aria-hidden="true">${['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map(d => `<span>${d}</span>`).join('')}</div>
      <div class="cal-grid" role="group" aria-label="${esc(cal.label(ym))}: tap a day for its plays">${cells.join('')}</div>
      <p class="cal-legend">Green with a plus is a winning day, red with a minus a losing day, gray is even. A ring marks a day still waiting on a result.${straightOnly(ledger) ? '' : ' A parlay counts once, never one win per leg. Personal tickets without a posted unit stake count in W–L, not units.'}</p>${assumedNote}${voidNote}${slips}${line}</section>`;
  };
  /* The top of every Results tab: since Nov 29, when the way we pick changed (owner, Dec 1), beside the whole season
     and the last game day. A view of the same record, never a restart. */
  const SINCE_DAY = '2026-11-29';
  const isSince = p => String(cal.dayKey(p)) >= SINCE_DAY;
  const tone = t => t.priced && t.net > 0 ? ' green' : t.priced && t.net < 0 ? ' red' : '';
  const resultTiles = (every, rows, ledger, label) => {
    const mine = cal.ledgerRows(every, ledger), full = cal.stats(cal.ledgerRows(rows, ledger), ledger);
    const last = mine.filter(p => RESULTS.includes(p.result)).map(cal.dayKey).filter(Boolean).sort().at(-1);
    const tile = (name, t) => `<div><small>${esc(name)}</small><b class="num">${esc(wl(t))}</b><span class="${tone(t).trim()}">${esc(t.priced ? units(t.net) : '–')}</span><span>${t.plays} graded</span></div>`;
    return `<section class="since" id="results-top" aria-label="${esc(LEDGERS.find(([k]) => k === ledger)[2])} record"><div class="since-row">${tile('Since Nov 29', cal.stats(mine.filter(isSince), ledger))}${tile(label, full)}${last ? tile(calDate(last), cal.stats(mine.filter(p => cal.dayKey(p) === last), ledger)) : ''}</div>
      <p class="small muted">We changed how we pick on Nov 29. Every play before that still counts in the season.</p></section>`;
  };
  /* What's working (owner, Dec 4: "learn and track it better to see where we need to improve"): the same graded plays by
     sport, by kind of bet and by side. A kind with under five graded plays joins one last row, so luck never tops the list. */
  const BET = { pts: 'points', reb: 'rebounds', ast: 'assists', rec: 'catches', recYds: 'receiving yards', rushYds: 'rushing yards', car: 'carries', passYds: 'passing yards',
    cmp: 'completions', att: 'pass attempts', moneyline: 'teams to win', spread: 'spreads', total: 'game totals' };
  const LANE = { gut_call: 'Full Sends', safer_combo: 'Safer combos', upset: 'Upset picks', personal: 'Personal straights' };
  const SPLITS = {
    best: [['Sport', p => p.league, 1], ['Bet', p => `${p.league} ${BET[p.kind === 'gamePicks' ? p.marketType : p.market] || 'other'}`, 5],
      ['Side', p => /\bunder\b/i.test(`${p.direction} ${p.title}`) ? 'Unders' : /\bover\b/i.test(`${p.direction} ${p.title}`) ? 'Overs' : 'Teams', 1],
      ['Price', p => !Number.isFinite(Number(p.odds)) ? 'No price' : Number(p.odds) > 0 ? 'Plus money' : Number(p.odds) <= -150 ? '−150 or shorter' : '−101 to −149', 3]],
    chef: [['Sport', p => p.league, 1]],
    double: [],
    fun: [['Kind', p => p.parlayStyle === 'double-dip' ? 'Double Dips' : 'Parlays and lottos', 1], ['Legs', p => (p.legs || []).length > 5 ? '6 or more legs' : `${(p.legs || []).length} legs`, 1]],
    all: [['Kind', p => p.parlayStyle === 'daily-double' ? 'Daily Doubles' : p.parlayStyle === 'double-dip' ? 'Double Dips' : C.isParlay(p) ? 'Parlays' : C.isHeadline(p) ? 'Straights' : LANE[p.lane] || 'Other straights', 1]],
  };
  /* Each kind of bet as a row: record and win rate, a bar for units won or lost (scaled to the biggest row), and the
     last ten results as squares. Three cards up top: the best spot, the leak and what is hot since Nov 29 (5+ plays). */
  const winRate = t => t.wins + t.losses ? Math.round(100 * t.wins / (t.wins + t.losses)) : null;
  const formOf = list => list.slice().sort((a, b) => String(a.kickoff || a.settledAt || '').localeCompare(String(b.kickoff || b.settledAt || ''))).slice(-10)
    .map(p => p.result === 'win' ? 'W' : p.result === 'loss' ? 'L' : 'P');
  const working = (rows, ledger) => {
    const spots = [];
    const tables = SPLITS[ledger].map(([name, key, min]) => {
      const groups = new Map();
      rows.filter(p => RESULTS.includes(p.result)).forEach(p => { const k = key(p); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(p); });
      const small = [...groups].filter(([, list]) => list.length < min).flatMap(([k, list]) => { groups.delete(k); return list; });
      /* The straights row keeps the Straights tab's own units, promo credits out. */
      const line = ([k, list]) => { const l = k === 'Straights' ? 'best' : ledger; return { k, list, all: cal.stats(list, l), now: cal.stats(list.filter(isSince), l) }; };
      const lines = [...groups].map(line).sort((a, b) => b.all.net - a.all.net);
      if (small.length) lines.push(line(['Everything else', small]));
      if (!lines.length) return '';
      if (SPLITS[ledger].length > 1) spots.push(...lines.filter(r => r.k !== 'Everything else' && r.all.priced && r.all.plays >= 5));
      const top = Math.max(1, ...lines.map(r => Math.abs(r.all.net || 0)));
      return `<div class="ww-block" data-split="${esc(name)}"><p class="ww-h">By ${esc(name.toLowerCase())}</p>${lines.map(r => {
        const rate = winRate(r.all), form = formOf(r.list), width = r.all.priced ? Math.round(50 * Math.abs(r.all.net) / top) : 0;
        return `<div class="ww-row"><div class="ww-name"><b>${esc(r.k)}</b><span><span class="ww-wl">${esc(wl(r.all))}</span>${rate == null ? '' : ` · ${rate}%`}${r.now.plays ? ` · <span class="ww-since">since Nov 29 <span class="ww-now">${esc(wl(r.now))}</span></span>` : ''}</span></div>`
          + `<b class="ww-u num${tone(r.all)}">${esc(r.all.priced ? units(r.all.net) : '–')}</b>`
          + `<div class="ww-bar" aria-hidden="true"><i class="${r.all.net < 0 ? 'neg' : 'pos'}" style="width:${width}%"></i></div>`
          + `<div class="ww-form" role="img" aria-label="Last ${form.length}: ${esc(form.join(' '))}">${form.map(f => `<i class="${f.toLowerCase()}"></i>`).join('')}</div></div>`;
      }).join('')}</div>`;
    }).filter(Boolean).join('');
    if (!tables) return '';
    const best = spots.length ? spots.reduce((a, b) => b.all.net > a.all.net ? b : a) : null;
    const leak = spots.length ? spots.reduce((a, b) => b.all.net < a.all.net ? b : a) : null;
    const hot = spots.filter(r => r.now.plays >= 5 && r.now.priced).reduce((a, b) => !a || b.now.net > a.now.net ? b : a, null);
    const card = (cls, label, r, t, note) => `<div class="ww-card ${cls}"><small>${esc(label)}</small><b>${esc(r.k)}</b><span class="ww-big num${tone(t)}">${esc(units(t.net))}</span><span>${esc(wl(t))} · ${esc(note)}</span></div>`;
    const cards = [best && best.all.net > 0 ? card('up', 'Best spot', best, best.all, 'this season') : '',
      leak && leak.all.net < 0 ? card('down', 'Leaking', leak, leak.all, 'this season') : '',
      hot && hot.now.net > 0 ? card('hot', 'Hot lately', hot, hot.now, 'since Nov 29') : ''].join('');
    return section('What’s working', `${cards ? `<div class="ww-cards">${cards}</div>` : ''}${tables}`, '',
      'Units at the prices we posted, best to worst. The squares are each spot’s last ten results. This is how we decide what to play more of and what to drop.');
  };
  const moreGroup = (title, links) => `<p class="eyebrow more-group">${title}</p><div class="list-links">${links}</div>`;
  /* One sport's research status: a paper trial, data collection or scores only. Shared by Today and Record › Trials. */
  const trialCard = (lg, lab, trials) => {
    const market = ((lab || {}).leagues || {})[lg], trial = ((trials || {}).leagues || {})[lg];
    if (!market && !trial && (!lab || !trials)) return `<div class="card"><p class="eyebrow">${esc(LEAGUE_NAME[lg] || lg)}</p><p class="small muted" style="margin-top:6px">Trial data is unavailable right now. <button type="button" class="btn small" data-retry>Try again</button></p></div>`;
    if (!market && !trial) return `<div class="card"><p class="eyebrow">${esc(LEAGUE_NAME[lg] || lg)} <span class="badge research">Scores only</span></p><p class="small" style="margin-top:6px">Schedules and scores are live. No model record or projections yet.</p><p class="small" style="margin-top:8px"><a href="#games/live?sport=${esc(lg)}">Live scores →</a></p></div>`;
    const count = (trial && trial.record) || {}, graded = (count.win || 0) + (count.loss || 0) + (count.push || 0);
    const ready = trial && trial.readiness;
    const status = ready ? `${ready.stage === 'live-picks' ? 'NBA picks active' : ready.stage === 'live-trial' ? 'Live trial' : ready.stage === 'paper' ? 'Paper stage' : 'Log stage'}` : trial ? 'Trial model' : 'Collecting data';
    const body = trial ? `<p style="margin-top:6px"><b class="num">${graded ? `${count.win}–${count.loss}${count.push ? '–' + count.push : ''}` : 'Pending'}</b> <span class="small muted">trial totals record · ${esc(trial.recorded || 0)} projections saved</span></p><p class="small muted">${graded ? `${graded} trial leans graded at their saved lines. Not official plays.` : 'No graded trial leans yet. The record starts with saved pregame projections, never backfilled results.'}</p>`
      : `<p style="margin-top:6px">${esc(market.gamesQuoted)} games with saved lines · ${esc(market.gamesGraded)} finals linked</p><p class="small muted">Collected games, not prediction wins. Building the history a model needs.</p>`;
    const upcoming = ((trial || {}).upcoming || []).filter(r => Date.parse(r.kickoff) > Date.now());
    const seasons = (trial || market || {}).seasons || [];
    return `<div class="card"><p class="eyebrow">${esc(LEAGUE_NAME[lg] || lg)} <span class="badge ${trial ? 'trial' : 'research'}">${esc(status)}</span></p>${body}
      ${upcoming.length ? `<div class="receipts" style="margin-top:8px">${upcoming.slice(0, 8).map(r => `<div class="receipt" style="grid-template-columns:minmax(0,1fr)"><div><b>${esc(r.away)} at ${esc(r.home)}</b><span>Projected total ${esc(r.projection)} · saved line ${esc(r.line)} · ${esc(whenShort(r.kickoff))} · price checked ${esc(whenShort(r.capturedAt))}${r.sparse ? ' · thin history' : ''}</span></div></div>`).join('')}</div>` : ''}
      ${seasons.length ? `<details class="more-box" data-box="trial-history:${esc(lg)}" style="margin-top:8px"><summary>Season history</summary><div class="table-wrap"><table class="t"><tbody>${seasons.map(row => `<tr><td>${esc(row.season)} · ${row.phase === 'playoffs' ? 'Playoffs' : row.phase === 'regular' ? 'Regular season' : 'Stage not recorded'}</td><td class="n">${trial ? `${esc(row.recorded)} saved` : `${esc(row.gamesQuoted || 0)} quoted in this stage`}</td><td class="n">${trial ? (() => { const r = row.record || {}; const n = (r.win || 0) + (r.loss || 0) + (r.push || 0); return n ? `${r.win || 0}–${r.loss || 0}${r.push ? '–' + r.push : ''}` : 'Pending'; })() : `${esc(row.gamesGraded || 0)} finals`}</td></tr>`).join('')}</tbody></table></div>${trial ? '' : '<p class="small muted" style="margin-top:6px">A game recorded in more than one stage is counted in each.</p>'}</details>` : ''}
      <p class="small" style="margin-top:8px"><a href="#games/live?sport=${esc(lg)}">Live scores →</a></p></div>`;
  };

  const views = { trialCard, resultTiles, working };
  /* ---------- player page (lazy since the Kitchen Ticket release, to keep the first-load shell in budget) ---------- */
  views.record = async route => {
    const tab = route.tab || 'official';
    const [today, board, lab, trials, official, recordData] = await Promise.all([get('app/today.json'), maybe('scoreboard.json'), tab === 'trials' ? maybe('market-lab.json') : null, tab === 'trials' ? maybe('app/sport-research.json') : null, allPicks(), get('app/record.json')]);
    const every = [...new Map([...official, ...(recordData.communityPicks || [])].map(p => [p.id, p])).values()];
    const climbRoute = tab === 'climb' ? recordData.climbRoute : null;
    indexGames(today);
    const all = every.filter(inLeague);
    const archive = C.recordArchive(all, state.record.season, state.record.phase);
    const rows = archive.rows;
    const sel = state.league === 'ALL' ? null : state.league;
    const curSeasons = [...new Set(Object.entries(archive.currentByLeague).filter(([k]) => !sel || k === sel).map(([, v]) => v))];
    const curPhases = [...new Set(Object.entries(archive.phaseByLeague).filter(([k]) => !sel || k === sel).map(([, v]) => v))];
    const curSeasonLabel = curSeasons.length === 1 ? `This season · ${curSeasons[0]}` : 'Current seasons';
    const curPhaseLabel = curPhases.length === 1 ? `Current stage · ${curPhases[0] === 'playoffs' ? 'Playoffs' : 'Regular season'}` : 'Current stages';
    const seasonLabel = archive.selectedSeason === 'current' ? curSeasonLabel.replace('This season · ', '') : archive.selectedSeason === 'all' ? 'All seasons' : String(archive.selectedSeason);
    const phaseLabel = archive.selectedPhase === 'current' ? curPhaseLabel.replace('Current stage · ', '') : archive.selectedPhase === 'all' ? 'Full season' : archive.selectedPhase === 'playoffs' ? 'Playoffs' : 'Regular season';
    const showSeason = archive.seasons.length > 1, hasPlayoffs = all.some(p => C.recordPhaseOf(p) === 'playoffs');
    const nonDefault = state.record.season !== 'current' || state.record.phase !== 'current';
    const recordLabel = nonDefault ? (archive.selectedSeason === 'all' ? 'All seasons' : `${seasonLabel} · ${phaseLabel}`) : curPhases.length === 1 && curPhases[0] === 'playoffs' ? 'Playoffs' : 'This season';
    const recordHref = path => `${path}${state.league === 'ALL' ? '' : `?sport=${encodeURIComponent(state.league)}`}`;
    const tabs = route.standalone ? '' : `<div class="toolbar">${segLinks(LEDGERS.map(([, key, name]) => [recordHref(key === 'official' ? '#record' : `#record/${key}`), name, key]), tab)}</div>`;
    const top = route.standalone ? head('The Climb', '$50 to $1,000, one step at a time', 'Each winning step rides into the next. A step posts only when a great one shows up, and every step is graded here in dollars.')
      : head('Results', 'Every play, graded in public', `Win or lose, at the price and book we posted.${state.league !== 'ALL' ? ` Showing ${esc(LEAGUE_NAME[state.league])}.` : ''}`)
        + (tab === 'model' ? '<a class="back" href="#record">← Results</a>' : '');
    const clvById = new Map(((board || {}).picks || {}).rows?.map(r => [r.id, r.clv]) || []);
    const pickers = !showSeason && !hasPlayoffs ? '' : `<div class="toolbar">${showSeason ? `<label class="sr" for="rs">Season</label><select id="rs" class="select" data-select="season">${[['current', curSeasonLabel], ...archive.seasons.filter(v => curSeasons.length !== 1 || String(v) !== String(curSeasons[0])).map(v => [String(v), String(v)]), ['all', 'All seasons']].map(([v, l]) => `<option value="${esc(v)}"${String(archive.selectedSeason) === v ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select>` : ''}
      ${hasPlayoffs ? `<label class="sr" for="rp">Stage</label><select id="rp" class="select" data-select="phase">${[['current', curPhaseLabel], ['regular', 'Regular season'], ['playoffs', 'Playoffs'], ['all', 'Full season']].filter(([v]) => curPhases.length !== 1 || v !== curPhases[0]).map(([v, l]) => `<option value="${v}"${archive.selectedPhase === v ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select>` : ''}</div>
      ${nonDefault ? `<p class="small muted" style="margin:-4px 0 12px">Showing ${esc(seasonLabel)} · ${esc(phaseLabel)}. A new season or the first playoff play starts a fresh default view; older results stay in the archive.</p>` : ''}`;
    const rq = state.record.q.trim().toLowerCase();
    const matches = p => !rq || [p.title, p.displayTitle, p.player, p.kind, p.result, p.book, bookLabel(p.book)].some(v => String(v || '').toLowerCase().includes(rq));
    const search = `<div class="toolbar"><div class="grow"><label class="sr" for="rq">Search the plays</label><input id="rq" class="search" type="search" placeholder="Search by player, team or market" value="${esc(state.record.q)}" data-input="rq" autocomplete="off" maxlength="160"></div></div>`;
    const ledger = (LEDGERS.find(([, key]) => key === tab) || [])[0];
    const weeksOf = list => {
      const byWeek = new Map();
      list.forEach(p => { const w = C.weekOf(p.kickoff || p.settledAt || p.publishedAt) || '0000-00-00'; if (!byWeek.has(w)) byWeek.set(w, []); byWeek.get(w).push(p); });
      return [...byWeek].sort((a, b) => b[0].localeCompare(a[0])).map(([w, items], i) => {
        const t = cal.stats(items, ledger);
        return `<details class="week" data-box="week:${esc(w)}${rq ? ':q' : ''}"${i === 0 || rq ? ' open' : ''}><summary class="week-head"><span><b>${w === '0000-00-00' ? 'Undated' : `Week of ${esc(weekLabel(w))}`}</b></span><span>${esc(`${wl(t)} · ${units(t.net)}${t.assumed ? ` · incl. ${t.assumed} at assumed −115` : ''} · ${items.length} play${items.length === 1 ? '' : 's'}`)}</span></summary><div class="receipts">${items.map(p => receipt(p, clvById)).join('')}</div></details>`;
      }).join('');
    };

    if (ledger) {
      const list = cal.ledgerRows(rows, ledger), straight = rows.filter(p => !C.isParlay(p) && C.isHeadline(p));
      const notPosted = rows.filter(p => !C.countsPublic(p)), imported = straight.filter(p => p.result && C.isUnpricedImport(p));
      const open = list.filter(p => !p.result && !p.historicalImport).sort((a, b) => String(a.kickoff).localeCompare(String(b.kickoff)));
      const settled = list.filter(p => p.result && matches(p)).sort((a, b) => String(b.kickoff || b.settledAt).localeCompare(String(a.kickoff || a.settledAt)));
      const full = cal.stats(list, ledger);
      /* Did the market move our way before the game? Football: our posted line against the last comparable line
         (scoreboard). NBA: the last stored same-book price before tip (build: market_move). A market read, not a result. */
      const moveRows = ledger !== 'best' ? [] : [['Football', straight.filter(p => ['NFL', 'CFB'].includes(p.league)).map(p => clvById.get(p.id)).filter(isNum).map(c => c > 0 ? 'toward' : c < 0 ? 'against' : 'flat')],
        ['NBA', straight.filter(p => p.league === 'NBA' && p.marketMove).map(p => p.marketMove.moved)]]
        .map(([sport, moves]) => [sport, ['toward', 'against', 'flat'].map(kind => moves.filter(m => m === kind).length)]).filter(([, n]) => n[0] + n[1] + n[2]);
      const marketPanel = moveRows.length ? section('Did the market move our way?', `<div class="table-wrap"><table class="t"><thead><tr><th>Sport</th><th class="n">Our way</th><th class="n">Against us</th><th class="n">Held</th></tr></thead><tbody>${moveRows.map(([sport, [toward, against, flat]]) =>
        `<tr><td>${esc(sport)}</td><td class="n">${toward}</td><td class="n">${against}</td><td class="n">${flat}</td></tr>`).join('')}</tbody></table></div>`, '',
        'Did the line or price move toward our side between posting and the game? Our way more often than not is an early sign of real skill; it is not a result. NBA uses the last DraftKings or FanDuel price stored before tip.') : '';
      const groups = new Map();
      for (const p of all) { if (!Number.isInteger(Number(p.season))) continue; const key = [p.league, p.season, C.recordPhaseOf(p)].join('|'); if (!groups.has(key)) groups.set(key, []); groups.get(key).push(p); }
      const compact = items => { const t = C.summaryOf(items); return items.length ? `${wl(t)}${t.pending ? ` · ${t.pending} pending` : ''}` : '—'; };
      const archiveRows = [...groups].sort((a, b) => b[0].localeCompare(a[0])).map(([key, items]) => { const [lg, season, phase] = key.split('|');
        return [`${lg} ${season} · ${phase === 'playoffs' ? 'Playoffs' : 'Regular season'}`, compact(cal.ledgerRows(items, 'best')), compact([...cal.ledgerRows(items, 'double'), ...cal.ledgerRows(items, 'fun')]), compact(items.filter(p => C.isLadder(p) && C.countsPublic(p)))]; });
      return `${top}${tabs}${resultTiles(every.filter(inLeague), rows, ledger, recordLabel)}${calendar(every, ledger)}${pickers}
        ${working(list, ledger)}
        ${open.length ? section('Not graded yet', `<div class="receipts">${open.map(p => receipt(p, clvById)).join('')}</div>`, '', 'Graded at the price we posted, even if the price has moved since.') : ''}
        ${marketPanel}
        ${section('Every result', `${search}${settled.length ? weeksOf(settled) : `<p class="muted">${rq ? 'No play matches. Try a player, a team or a market.' : 'Nothing settled yet. Plays show here once their games are final.'}</p>`}`)}
        ${full.assumed || full.credits ? `<p class="small muted">${full.assumed ? `${full.assumed} Week 1 plays had no recorded price. They count in W–L at an assumed −115 and stay out of the units.` : ''}${full.credits ? ` Promo credits of ${full.credits}u are not counted as winnings.` : ''}</p>` : ''}
        ${ledger === 'best' ? postedChanceResults(straight) : ''}
        ${ledger === 'best' && imported.length ? `<details class="more-box"><summary>Week 1 hand-posted legs (no prices) · ${esc(wl(C.summaryOf(imported)))} · not counted</summary><div class="receipts">${imported.map(p => receipt(p, clvById)).join('')}</div></details>` : ''}
        ${notPosted.length ? `<details class="more-box" data-box="not-posted"><summary>Not posted · ${notPosted.length} · not counted</summary><div class="receipts">${notPosted.map(p => `<p><a href="#pick/${esc(p.id)}">${esc(niceTitle(p.displayTitle || p.title))}</a></p>`).join('')}</div></details>` : ''}
        ${archiveRows.length ? `<details class="more-box" data-box="archive"><summary>Season archive</summary><div class="table-wrap"><table class="t"><thead><tr><th>Season</th><th class="n">Straights</th><th class="n">Tickets</th><th class="n">Climb steps</th></tr></thead><tbody>${archiveRows.map(r => `<tr><td>${esc(r[0])}</td><td class="n">${esc(r[1])}</td><td class="n">${esc(r[2])}</td><td class="n">${esc(r[3])}</td></tr>`).join('')}</tbody></table></div></details>` : ''}
        <p class="small" style="margin-top:14px"><a href="#climb">The Climb ›</a> · <a href="#record/model">How our model did against the closing line ›</a> · <a href="#vegas">Vegas vs reality ›</a></p>`;
    }
    if (tab === 'climb') {
      const lad = C.theLadder(every);
      const acc = lad.accounting;
      const money = n => `$${(Number(n) || 0).toLocaleString('en-US', { maximumFractionDigits: 2 })}`;
      /* The route art shows posted steps only, so a new run with none yet skips the empty graphic. */
      const routeHtml = climbRoute && (climbRoute.rows || []).some(row => row.kind === 'cashed' || row.kind === 'open') ? `<section id="route" class="climb-route" aria-label="Current Climb route">
        <img class="climb-route-art" src="${esc(climbRoute.image)}?v=${esc(String((today || {}).generatedAt || '').replace(/\W/g, ''))}" alt="Current Climb: posted steps and actual balances" loading="lazy">
        <h2>${climbRoute.fullRollover ? '$50 to $1K Climb' : 'Climb'} #${esc(climbRoute.run)}</h2>
        <p class="small muted">Posted steps and actual returns.</p>
        <div class="climb-route-steps">${(climbRoute.rows || []).filter(row => row.kind === 'cashed' || row.kind === 'open').map(row => {
          const stateText = row.kind === 'cashed' ? '✓ Cashed' : 'Open · not settled';
          const legs = `<div class="climb-route-legs">${(row.legs || []).map((leg, i) => `<a href="${esc(leg.href || '#record/climb')}">${esc(leg.title || `Leg ${i + 1}`)}${leg.odds != null ? ` · ${esc(oddsText(leg.odds))}` : ''}${leg.book ? ` · ${esc(bookLabel(leg.book))}` : ''} ›${leg.why ? `<small>Why: ${esc(leg.why)}</small>` : ''}</a>`).join('')}</div>`;
          return `<div class="climb-route-step ${esc(row.kind)}"><div class="climb-route-head"><b>Step ${esc(row.step)} · ${esc(stateText)}</b><span>${esc(row.league || '')} ${esc(row.day || '')} ${esc(row.clock || '')}</span></div>
            <p>${esc(money(row.bet))} bet → ${esc(money(row.cashes))} ${row.kind === 'cashed' ? 'returned' : 'returns if it wins'}${climbRoute.fullRollover ? '' : ` · ${esc(money(row.bank))} ${row.kind === 'cashed' ? 'banked' : 'to bank on a win'}`}</p>${legs}</div>`;
        }).join('')}</div><p class="climb-route-bank">Current climb · ${climbRoute.fullRollover ? '' : `${esc(money(climbRoute.banked))} banked · `} ${esc(money(climbRoute.stake))} ${lad.open ? 'riding' : 'available'}</p></section>` : '';
      /* The same-day $100 to $1,000 (owner, Dec 19): four legs in one day, posted legs only. */
      const sameDay = ((recordData.sameDay || {}).runs || []).slice(0, 5).map((run, i) => `<details class="cl-run" data-box="same-day:${esc(run.date)}"${i ? '' : ' open'}><summary><b>${esc(C.dayLabel(run.date + 'T17:00:00Z'))}</b><span class="cl-story">${run.state === 'done' ? `finished with ${esc(money(run.money))}` : run.state === 'ended' ? `ended at leg ${esc(run.legs.length)}` : `${esc(money(run.money))} riding`}</span></summary>
        ${run.legs.map(leg => `<p style="margin:0;padding:0 14px 12px"><b>${esc(leg.leg)}. ${esc(leg.bet)}</b> ${esc(oddsText(leg.odds))} ${esc(leg.book)}<br><span class="small muted">${esc(leg.game)}, ${esc(leg.time)} · ${esc(money(leg.stake))} to ${esc(money(leg.returns))} · ${leg.result ? `${esc({ win: 'Won', loss: 'Lost', push: 'Push' }[leg.result])}, final ${esc(leg.final)}` : 'Open'}</span></p>`).join('')}</details>`).join('');
      const sameDayHtml = sameDay ? `<section aria-label="Same-day $100 to $1,000" style="margin:20px 0"><h2>$100 to $1,000 in one day</h2><p class="small muted">Four legs, big slates only. Each win rides into the next leg, and a miss ends the day.</p><div style="margin-top:10px">${sameDay}</div></section>` : '';
      /* On break (dated in the build): the note leads and nothing reads as a step being prepared. An open step
         always shows. Past runs and lifetime dollars are unchanged. */
      const onBreak = Boolean(recordData.climbBreak && recordData.climbBreak.note && !lad.open);
      /* Owner, Dec 1: the page "looks negative". It now tells the story first: the road to $1,000 with the best climb
         marked, the highlights, then every climb as its own attempt with its path of hits and misses. Every step and the
         lifetime dollars stay on the page, in a plain ledger line rather than the headline. */
      const START = lad.start || 50, GOAL = lad.goal || 1000;
      /* Owner, Dec 7: from run 6 the Climb is the public Christmas Tasting Menu, $50 to $500 by Christmas and then on
         to $1,000. One shot: a miss ends the menu. Each win is a course. */
      const openRun = Number(((lad.open || {}).ladder || {}).run) || 0;
      /* Owner, Dec 11: run 7 is Low & Slow, the Christmas roast: $50 cooks into $1,000 by Christmas Day, one oven
         hour a day. One shot: burnt ends it. */
      const slow = Number(lad.run) >= 7 || openRun >= 7;
      const menu = !slow && (Number(lad.run) >= 6 || openRun >= 6);
      const COURSES = ['Amuse-bouche', 'Soup', 'Salad', 'Fish', 'Main', 'Cheese', 'Seconds'];
      const riding = lad.banked + lad.stake;
      const courseName = riding < 500 ? COURSES[Math.min(lad.step, COURSES.length) - 1] : 'after dinner';
      const menuTop = slow
        ? head('Low & Slow', '$50 to $1,000 by Christmas Day', 'The Christmas roast: one heavy favorite a day, one oven hour at a time, and the whole return rides into the next. One shot: burnt ends it. Every hour is graded here in dollars.')
        : head('Christmas Tasting Menu', '$50 to $500 by Christmas, then on to $1,000', 'One course at a time, and the whole plate rides into the next. One shot: a miss ends the menu. Every course is graded here in dollars.');
      const runs = new Map();
      lad.history.forEach(p => { const run = Number((p.ladder || {}).run) || 0; if (!runs.has(run)) runs.set(run, []); runs.get(run).push(p); });
      /* A climb's high point is its bank plus what rides after a win, the same figure as Best climb. */
      const valueAfter = p => { const i = p.ladder || {}, bank = Number(i.bankedAfter), ride = Number(i.nextStake);
        return Number.isFinite(bank) && Number.isFinite(ride) && i.nextStake != null ? bank + ride : Number(i.payout) || 0; };
      const peakOf = steps => Math.max(START, ...steps.filter(p => p.result === 'win').map(valueAfter));
      const streakOf = steps => steps.reduce((acc, p) => p.result === 'win' ? { now: acc.now + 1, best: Math.max(acc.best, acc.now + 1) } : p.result === 'loss' ? { now: 0, best: acc.best } : acc, { now: 0, best: 0 }).best;
      const climbList = [...runs.entries()].sort((a, b) => b[0] - a[0]);
      const longest = Math.max(0, ...climbList.map(([, steps]) => streakOf(steps)));
      const bestRun = climbList.slice().sort((a, b) => peakOf(b[1]) - peakOf(a[1]) || a[0] - b[0])[0];
      const pos = v => Math.max(0, Math.min(100, 100 * Math.log(Math.max(Number(v) || START, START) / START) / Math.log(GOAL / START)));
      const live = !onBreak && lad.open ? Number((lad.open.ladder || {}).stake) || lad.stake : null;
      const stops = [START, 100, 250, 500, GOAL];
      const track = `<div class="cl-track" role="img" aria-label="Best climb so far reached ${esc(money(lad.best))} of the ${esc(money(GOAL))} goal">
        <div class="cl-rail"><span class="cl-fill" style="width:${pos(lad.best).toFixed(1)}%"></span>${live ? `<span class="cl-now" style="left:${pos(live).toFixed(1)}%" title="Riding now"></span>` : ''}</div>
        <div class="cl-stops">${stops.map((v, i) => `<span class="${i === 0 ? 'first' : i === stops.length - 1 ? 'last' : ''}" style="left:${pos(v).toFixed(1)}%">${v >= GOAL ? (slow ? '🔥 DONE $1K' : menu ? '🌙 $1K' : '🏁 $1K') : menu && v === 500 ? '🍰 $500' : esc(money(v))}</span>`).join('')}</div></div>`;
      const lastRung = lad.history[lad.history.length - 1] || {};
      const burnt = slow && !lad.open && lastRung.result === 'loss' && Number((lastRung.ladder || {}).run) >= 7;
      const doneClimb = slow && !lad.open && lad.climbs.find(c => Number(c.run) >= 7);
      const status = burnt ? `<p class="cl-status"><b>Low &amp; Slow burnt at hour ${esc((lastRung.ladder || {}).step || 1)}</b>.</p><p class="cl-sub">One shot, and it is over. Every hour stays below.</p>`
        : doneClimb ? `<p class="cl-status"><b>Low &amp; Slow is done</b>: ${esc(money(doneClimb.final))}.</p><p class="cl-sub">The Christmas roast came out of the oven. Every hour stays below.</p>`
        : slow && !onBreak
        ? (lad.open ? `<p class="cl-status"><b>Low &amp; Slow · hour ${esc(lad.step)} is in the oven</b>: ${esc(money(live))} riding.</p><p class="cl-sub">Tonight's cook is on the table. <a href="#today">See Today</a>.</p>`
          : `<p class="cl-status"><b>Hour ${esc(lad.step)} is next</b>: ${esc(money(riding))} rides.</p><p class="cl-sub">One cook a day through Christmas Day. Every past climb stays below.</p>`)
        : menu && !onBreak
        ? (lad.open ? `<p class="cl-status"><b>Tasting Menu · course ${esc(lad.step)} is live</b>: ${esc(money(live))} riding.</p><p class="cl-sub">A course is on the table now. <a href="#today">See Today</a>.</p>`
          : `<p class="cl-status"><b>Course ${esc(lad.step)}${courseName ? ` (${esc(courseName)})` : ''} is next</b>: ${esc(money(riding))} rides.</p><p class="cl-sub">It goes out when a great one shows up. Every past climb stays below.</p>`)
        : onBreak
        ? `<p class="cl-status"><b>${esc(recordData.climbBreak.note)}</b></p><p class="cl-sub">${lad.step > 1 ? `Climb #${esc(lad.run)} picks up at step ${esc(lad.step)} with ${esc(money(lad.banked + lad.stake))}.` : `Climb #${esc(lad.run)} starts with a fresh ${esc(money(START))}.`} Every past climb stays below.</p>`
        : lad.open ? `<p class="cl-status"><b>Climb #${esc(lad.run)} · step ${esc(lad.step)} is live</b>: ${esc(money(live))} riding.</p><p class="cl-sub">A step is open now. <a href="#today">See Today</a>.</p>`
          : `<p class="cl-status"><b>Current climb #${esc(lad.run)} · step ${esc(lad.step)}</b>: ${esc(money(lad.banked + lad.stake))} of ${esc(money(GOAL))}.</p><p class="cl-sub">The next step posts when a great one shows up.</p>`;
      const hero = `<section class="cl-hero" aria-label="The road to $1,000">${status}${track}<p class="cl-best">Best climb so far: <b>${esc(money(lad.best))}</b>${bestRun && peakOf(bestRun[1]) > START ? ` · climb #${esc(bestRun[0])}` : ''}</p></section>`;
      const steps = acc.wins + acc.losses;
      const tiles = `<div class="kpis cl-kpis"><div class="kpi"><small>Steps cashed</small><b class="num">${esc(acc.wins)} of ${esc(steps)}</b><span>${steps ? `${Math.round(100 * acc.wins / steps)}% of steps` : 'none yet'}</span></div>
        <div class="kpi"><small>Longest run</small><b class="num">${esc(longest)} straight</b><span>wins in one climb</span></div>
        <div class="kpi"><small>Best climb</small><b class="num">${esc(money(lad.best))}</b><span>highest bank + ride</span></div>
        <div class="kpi"><small>Banked so far</small><b class="num">${esc(money(lad.saved))}</b><span>kept even after a miss</span></div></div>
        <p class="cl-ledger">Lifetime in dollars: ${esc(money(acc.wagered))} wagered, ${esc(money(acc.returned))} returned · Net <b>${acc.net < 0 ? '−' : '+'}${esc(money(Math.abs(acc.net)))}</b></p>`;
      const dots = list => list.map(p => `<span class="cl-dot ${p.result === 'win' ? 'hit' : p.result === 'loss' ? 'miss' : 'push'}" aria-hidden="true">${p.result === 'win' ? '✓' : p.result === 'loss' ? '✗' : '–'}</span>`).join('');
      const story = (run, list) => {
        const wins = list.filter(p => p.result === 'win').length, last = list[list.length - 1] || {}, peak = peakOf(list);
        const done = lad.climbs.find(c => c.run === run);
        const end = done ? (done.closed ? `closed at ${money(done.final)}` : `reached ${money(GOAL)} 🏁`)
          : last.result === 'loss' ? `ended at step ${(last.ladder || {}).step || list.length}` : 'still climbing';
        if (!wins && last.result === 'loss') return 'missed step 1';
        return `${wins} cashed${wins > 1 ? ' in a row' : ''}${peak > START ? ` · peaked at ${money(peak)}` : ''} · ${end}`;
      };
      const climbs = climbList.map(([run, list]) => `<details class="cl-run" data-box="climb-run:${esc(run)}"${bestRun && run === bestRun[0] ? ' open' : ''}><summary><span class="cl-dots">${dots(list)}</span><b>Climb #${esc(run || '?')}</b><span class="cl-story">${esc(story(run, list))}</span></summary>
        <div class="receipts">${list.slice().reverse().map(climbRow).join('')}</div></details>`).join('');
      const how = slow ? '<div class="card cl-how"><p>The roast starts with $50, one heavy favorite a day, and the whole winning return rides into the next hour. $1,000 is Done. One shot: a loss burns it, with no restart.</p></div>'
        : menu ? '<div class="card cl-how"><p>The menu starts with $50, and the whole winning return rides into the next course. One shot: a miss ends the menu, with no restart.</p></div>'
        : `<div class="card cl-how"><p>${lad.fullRollover ? 'Every climb starts with $50, and the whole winning return rolls into the next step.' : 'Every climb starts with $50. Each win banks 20% and rolls 80% into the next step.'} A miss ends that climb, and the next one starts fresh.</p></div>`;
      return `${menu || slow ? menuTop : top}${tabs}${hero}${sameDayHtml}${onBreak ? '' : routeHtml}${tiles}${how}
        ${section('Every climb', climbs || '<p class="muted">No settled steps yet.</p>', '', `Every step of every climb, win or lose, in dollars.${lad.climbs.filter(c => !c.closed).length ? ` Climbs finished: ${lad.climbs.filter(c => !c.closed).length}.` : ''} Tap a climb for its steps.`)}`;
    }
    if (tab === 'model') {
      if (!FOOTBALL.includes(state.league) && state.league !== 'ALL') return `${top}${tabs}${empty(`${LEAGUE_NAME[state.league]} is in research, not official picks yet`, `<a href="#record/trials">See its trial →</a> · <a href="#vegas/${esc(state.league)}">Vegas vs reality →</a>`, 'research')}`;
      const card = C.projectionScorecard(board, every, FOOTBALL.includes(state.league) ? state.league : 'ALL');
      const live = ((board || {}).live || []).filter(inLeague);
      const back = ((board || {}).backtest || []).filter(inLeague);
      const markets = state.league === 'CFB' ? [] : (((board || {}).props || {}).markets || []);
      const clvRows = (((board || {}).picks || {}).rows || []).filter(inLeague);
      const clv = clvSummary(clvRows);
      const closer = markets.filter(r => isNum(r.lineMiss) && isNum(r.projectionMiss) && r.lineMiss < r.projectionMiss).length;
      const modelTable = list => `<div class="table-wrap"><table class="t"><thead><tr><th>Model</th><th class="n">Games</th><th class="n">Winner</th><th class="n">Spread vs close</th><th class="n">Margin miss</th><th class="n">Close miss</th><th class="n">Totals vs close</th><th class="n">Total miss</th><th class="n">Closer than line</th><th class="n">Line moved our way</th><th class="n">80% range held</th></tr></thead><tbody>${list.map(r => { const s = r.summary || {};
        return `<tr><td>${esc(r.league === 'CFB' ? 'College' : r.league)} · ${esc(MODEL_NAME[r.model] || r.model)}<br><span class="tiny muted">${esc(r.season)}</span></td><td class="n">${esc(s.games)}</td><td class="n">${(s.winner || []).reduce((a, b) => a + b, 0) ? `${esc(rec3(s.winner))}<br><span class="tiny muted">${rate(s.winner)}</span>` : '<span class="muted" title="Not computed for this sample">–</span>'}</td><td class="n">${esc(rec3(s.side))}<br><span class="tiny muted">${rate(s.side)}</span></td><td class="n">${esc(C.fixed(s.marginMiss))}</td><td class="n">${esc(C.fixed(s.closeMarginMiss))}</td>
          <td class="n">${esc(rec3(s.ou))}<br><span class="tiny muted">${rate(s.ou)}</span></td><td class="n">${esc(C.fixed(s.totalMiss))}<br><span class="tiny muted">close ${esc(C.fixed(s.closeTotalMiss))}</span></td><td class="n">${rate(s.closerMargin)}</td><td class="n">${rate(s.movedToward)}</td><td class="n">${s.within80 != null ? Math.round(100 * s.within80) + '%' : '–'}</td></tr>`; }).join('')}</tbody></table></div>`;
      const weeksTable = list => list.filter(r => (r.weeks || []).length).map(r => `<details class="more-box" style="margin-top:8px"><summary>${esc(r.league === 'CFB' ? 'College' : r.league)} · ${esc(MODEL_NAME[r.model] || r.model)} · ${esc(r.season)} by week</summary><div class="table-wrap"><table class="t"><thead><tr><th>Week</th><th class="n">Games</th><th class="n">Winner</th><th class="n">Spread vs close</th><th class="n">Margin miss</th><th class="n">Close miss</th><th class="n">Totals vs close</th></tr></thead><tbody>${r.weeks.map(w =>
        `<tr><td>${esc(w.week === 'post' ? 'Postseason' : 'Week ' + w.week)}</td><td class="n">${esc(w.games)}</td><td class="n">${esc(rec3(w.winner))} <span class="tiny muted">${rate(w.winner)}</span></td><td class="n">${esc(rec3(w.side))}</td><td class="n">${esc(C.fixed(w.marginMiss))}</td><td class="n">${esc(C.fixed(w.closeMarginMiss))}</td><td class="n">${esc(rec3(w.ou))}</td></tr>`).join('')}</tbody></table></div></details>`).join('');
      return `${top}${tabs}<p class="muted small" style="margin-bottom:12px">How the model's final pregame calls did against the closing line. This is model accuracy, not betting profit. At −110, a bet must win more than 52.4% of the time to profit. Official plays are graded separately.</p>
        <p class="small" style="margin:-4px 0 12px"><a href="#vegas">Vegas vs reality: how often the closing line is right →</a></p>
        <div class="kpis"><div class="kpi"><small>Spread vs close</small><b class="num">${esc(rate(card.spread))}</b><span>${esc(card.spread.join('–'))}</span></div><div class="kpi"><small>Projected winners</small><b class="num">${esc(rate(card.moneyline))}</b><span>${esc(card.moneyline.join('–'))} · no price</span></div><div class="kpi"><small>Totals vs close</small><b class="num">${esc(rate(card.total))}</b><span>${esc(card.total.join('–'))}</span></div><div class="kpi"><small>Player props vs line</small><b class="num">${esc(rate(card.props))}</b><span>${esc(card.props.join('–'))} · ${esc(card.propsNote)}</span></div><div class="kpi"><small>Fun tickets</small><b class="num">${esc(rate(card.parlays))}</b><span>${esc(card.parlays.join('–'))} · tracked apart</span></div><div class="kpi"><small>Picks beat the close</small><b class="num">${clv.measured ? `${clv.beat}/${clv.measured}` : '–'}</b><span>${clv.measured ? `${clv.tied} tied · ${clv.lost} lost` : ''}</span></div></div>
        <p class="small muted" style="margin-top:8px">${esc(card.games)} graded games · through ${esc(card.updatedThrough ? dayLabel(card.updatedThrough) : '–')} · final pregame forecast. Projected winners are accuracy only, not a betting result, since there is no price and favorites usually win. Fun tickets are published results, tracked separately from best bets.</p>
        ${live.length ? section('Live record, by league', modelTable(live) + weeksTable(live), '', 'Published before kickoff. Miss = average points off the final. When the close misses by less, the market was the better forecast.') : ''}
        ${back.length ? `<details class="more-box" data-box="backtests"><summary>Backtests (never published) · ${back.length}</summary><div>${modelTable(back)}<p class="small muted" style="margin-top:6px">${esc(((board || {}).method || {}).backtest || 'Retrospective walk-forward. Never published, so it is evidence about the method, not a record.')}</p></div></details>` : ''}
        ${markets.length ? section('NFL player projections vs the DraftKings line', `<div class="table-wrap"><table class="t"><thead><tr><th>Market</th><th class="n">Graded</th><th class="n">Record</th><th class="n">Closer than line</th><th class="n">Our miss</th><th class="n">Line miss</th></tr></thead><tbody>${markets.map(r => `<tr><td>${esc(C.LABEL[r.market] || r.market)}</td><td class="n">${esc(r.graded)}</td><td class="n">${esc(rec3(r.record))}</td><td class="n">${rate(r.closerThanLine)}</td><td class="n">${esc(C.fixed(r.projectionMiss))}</td><td class="n">${esc(C.fixed(r.lineMiss))}</td></tr>`).join('')}</tbody></table></div>`, '',
          `The book line beat our projection in ${closer} of ${markets.length} markets. That is why we cut our raw numbers down before showing a chance.`) : ''}
        ${clvRows.length ? `<details class="more-box" data-box="clv"><summary>Closing-line value, play by play · ${clvRows.length}</summary><p class="small muted" style="margin:0 0 8px">${esc(((board || {}).method || {}).clv || 'Posted line vs the last comparable line before kickoff, in points, positive when better.')} Beating the close more often than not is the earliest sign of real skill; it is not a result.</p><div class="table-wrap"><table class="t"><thead><tr><th>Play</th><th class="n">Posted</th><th class="n">Last before kickoff</th><th class="n">CLV</th><th>Result</th></tr></thead><tbody>${clvRows.map(r => `<tr><td>${esc(niceTitle(r.title))}<br><span class="tiny muted">${esc(bookLabel(r.book) || '')} ${esc(oddsText(r.postedOdds))}</span></td><td class="n">${esc(r.postedLine ?? '–')}</td><td class="n">${esc(r.closeLine ?? '–')}${r.closeAt ? `<br><span class="tiny muted">${esc(r.closeSource || '')} · ${esc(r.minutesBeforeKickoff)} min before</span>` : ''}</td><td class="n ${r.clv > 0 ? 'green' : r.clv < 0 ? 'red' : ''}">${r.clv == null ? '–' : esc(C.signed(r.clv))}</td><td>${esc(r.result || 'pending')}</td></tr>`).join('')}</tbody></table></div></details>` : ''}`;
    }
    /* Trials: new sports collecting evidence, never official plays. */
    const leagues = ['NBA', 'WNBA', 'CBB', 'MLB', 'NHL', 'EPL', 'MLS'].filter(l => state.league === 'ALL' || state.league === l);
    if (!leagues.length) return `${top}${tabs}${empty('No trial in this view', 'Football has its own record. Pick another sport at the top, or see the model results.', 'research')}<p><a href="#record/model">Model vs market →</a></p>`;
    if (!lab && !trials) return `${top}${tabs}${empty('Trial data did not load', 'The trial and data-collection files are unavailable right now. <button type="button" class="btn small" data-retry>Try again</button>', 'research')}`;
    const cards = leagues.map(lg => trialCard(lg, lab, trials)).join('');
    return `${top}${tabs}<p class="muted small" style="margin-bottom:12px">New sports start on paper. Nothing here is a best bet until the trial earns it.</p>
      <div class="grid two">${cards || (lab || trials ? '' : '<p class="muted">Trial data did not load. <button type="button" class="btn small" data-retry>Try again</button></p>')}</div>`;
  };

  /* Vegas vs reality: how often the closing line was right, built from stored closing lines and finals.
     Every number arrives computed with its sample; this view only lays it out. History, never advice. */
  views.vegas = async route => {
    const back = '<a class="back" href="#record/model">← Model</a>';
    const top = head('Record', 'Vegas vs reality', 'How often the betting market got it right, from stored closing lines and final scores. Every number shows how many games it comes from.', back);
    const data = await maybe('app/vegas.json');
    const leagues = ((data || {}).leagues || []).filter(l => l && l.league && l.favorite);
    if (!leagues.length) return `${top}${empty('Vegas numbers did not load', 'The closing-line file is unavailable right now. <button type="button" class="btn small" data-retry>Try again</button>', 'research')}`;
    const want = String(route.league || state.league || '').toUpperCase();
    const lg = leagues.find(l => l.league === want) || leagues[0];
    /* Say so when the requested sport has no stored closing lines, rather than silently showing another. */
    const fallback = want && want !== 'ALL' && lg.league !== want ? `<p class="small muted" style="margin:-4px 0 12px">${esc(LEAGUE_NAME[want] || want)} has no stored closing lines here; showing ${esc(lg.name)}.</p>` : '';
    const n = v => isNum(v) ? Number(v).toLocaleString('en-US') : '–';
    const p = v => isNum(v) ? `${Number(v).toFixed(1)}%` : '–';
    const soccer = lg.sport === 'soccer', f = lg.favorite, s = lg.spread, t = lg.total;
    const unit = s ? (s.unit === 'goals' ? 'goals' : 'pts') : 'pts';
    const ats = soccer ? 'handicap' : 'spread';
    const date = v => { const d = new Date(`${v}T12:00:00Z`); return isNaN(d) ? '' : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' }); };
    const rec = x => soccer ? `${n(x.won)} won · ${n(x.drew)} drew · ${n(x.lost)} lost` : `${n(x.won)}–${n(x.lost)}`;
    const basis = { moneyline: 'by closing moneyline', spread: 'the spread favorite', '1x2': 'by win/draw/loss price' }[f.basis] || '';
    const kpi = (label, value, note) => `<div class="kpi"><small>${esc(label)}</small><b class="num">${esc(value)}</b><span>${esc(note)}</span></div>`;
    const per = v => Number(v) === 1 ? (unit === 'goals' ? 'goal' : 'pt') : unit;
    const within = list => (list || []).map((w, i) => i ? `within ${n(w.within)} ${per(w.within)} ${p(w.pct)}` : `within ${n(w.within)} ${per(w.within)} of the line ${p(w.pct)} of the time`).join(', and ');
    const chips = `<div class="toolbar">${segLinks(leagues.map(l => [`#vegas/${l.league}`, l.name, l.league]), lg.league)}</div>`;
    /* Built per league from that league's own numbers (scripts/vegas.py meaning). */
    const meaning = lg.meaning ? `<div class="card on-felt" style="margin-bottom:14px"><p><b>What this means:</b> ${esc(lg.meaning)}</p></div>` : '';
    const sources = (lg.sources || []).map(([name, games]) => `${name} ${n(games)}`).join(' · ');
    const scope = `<p class="small muted" style="margin:-4px 0 12px">${esc(lg.name)} · closing lines · ${esc((lg.seasons || {}).label || '')} · through ${esc(date(lg.through))} · ${n(lg.games)} final games stored</p>`;
    const kpis = `<div class="kpis">${kpi('Favorite won', p(f.pct), `${rec(f)} · n=${n(f.decided)}${f.tied ? ` · ${n(f.tied)} tie left out` : ''} · ${basis}`)}
      ${isNum(f.priced) ? kpi('Priced at', p(f.priced), `the odds' chance, book's cut removed · n=${n(f.decided)}`) : ''}
      ${s ? kpi('Favorite covered', p(s.favoritePct), `${n(s.favorite)} of ${n(s.n)} · ${n(s.push)} push${s.push === 1 ? '' : 'es'}`) : ''}
      ${t ? kpi(soccer ? 'Over 2.5 goals' : 'Over hit', p(t.overPct), `${n(t.over)} of ${n(t.n)}${isNum(t.priced) ? ` · priced ${p(t.priced)}` : ''}`) : ''}
      ${s && isNum(s.mae) ? kpi(`Avg ${ats} miss`, `${Number(s.mae).toFixed(1)} ${unit}`, `n=${n(s.missN)}`) : ''}
      ${t && isNum(t.mae) ? kpi('Avg total miss', `${Number(t.mae).toFixed(1)} ${unit}`, `n=${n(t.n)}`) : ''}</div>`;
    const sizes = (lg.sizes || []).length ? section('Picking winners by favorite size', `<div class="table-wrap"><table class="t"><thead><tr><th>Favored by</th><th class="n">Won</th><th class="n">Covered</th></tr></thead><tbody>${lg.sizes.map(b =>
      `<tr><td>${esc(b.label)}</td><td class="n">${p(b.wonPct)}<br><span class="tiny muted">${soccer ? `${n(b.won)}–${n(b.drew)}–${n(b.lost)}` : `${n(b.won)}–${n(b.lost)}`}</span></td><td class="n">${p(b.coverPct)}<br><span class="tiny muted">${n(b.covered)} of ${n(b.n)}</span></td></tr>`).join('')}</tbody></table></div>`, '',
      `Size is the closing ${soccer ? 'Asian handicap, in goals; won counts a draw as not won' : 'spread, in points'}. Covered counts pushes as not covered.`) : '';
    const cal = (lg.calibration || []).length ? section(`When Vegas says 70%, how often does it happen?`, `<div class="table-wrap"><table class="t"><thead><tr><th>Vegas said</th><th class="n">Priced</th><th class="n">Won</th></tr></thead><tbody>${lg.calibration.map(b =>
      `<tr><td>${b.low === 0 ? `Under ${n(b.high)}%` : b.high >= 100 ? `${n(b.low)}%+` : `${n(b.low)}–${n(b.high)}%`}</td><td class="n">${p(b.priced)}</td><td class="n">${p(b.won)}<br><span class="tiny muted">${n(b.wins)} of ${n(b.n)}${b.n < 30 ? '<br>too few to read' : ''}</span></td></tr>`).join('')}</tbody></table></div>`, '',
      'The favorite\'s chance from the closing odds with the book\'s cut removed, against how often it actually won.') : '';
    const atsBody = s ? `<div class="table-wrap"><table class="t"><tbody><tr><td>Favorite covered</td><td class="n">${p(s.favoritePct)}</td><td class="n muted">${n(s.favorite)}</td></tr><tr><td>Underdog covered</td><td class="n">${p(s.dogPct)}</td><td class="n muted">${n(s.dog)}</td></tr><tr><td>Push</td><td class="n">${p(s.pushPct)}</td><td class="n muted">${n(s.push)}</td></tr></tbody></table></div>
      <p class="small" style="margin-top:8px">The closing ${ats} missed the final margin by ${esc(isNum(s.mae) ? Number(s.mae).toFixed(1) : '–')} ${unit} on average (n=${n(s.missN)}). The margin landed ${esc(within(s.within))}.</p>` : '';
    const atsSec = s ? section(soccer ? 'Against the handicap' : 'Against the spread', atsBody, '', `n=${n(s.n)} games with a favorite.${soccer ? ' A half win counts as a cover and a half loss as a miss.' : ''}`) : '';
    const totSec = !t ? '' : section(soccer ? 'Over 2.5 goals' : 'Totals', soccer
      ? `<p>Over 2.5 goals hit ${esc(p(t.overPct))} of ${n(t.n)} games. The closing prices said ${esc(p(t.priced))}.</p>`
      : `<div class="table-wrap"><table class="t"><tbody><tr><td>Over</td><td class="n">${p(t.overPct)}</td><td class="n muted">${n(t.over)}</td></tr><tr><td>Under</td><td class="n">${p(t.underPct)}</td><td class="n muted">${n(t.under)}</td></tr><tr><td>Push</td><td class="n">${p(t.pushPct)}</td><td class="n muted">${n(t.push)}</td></tr></tbody></table></div>
        <p class="small" style="margin-top:8px">The closing total missed the final points by ${esc(isNum(t.mae) ? Number(t.mae).toFixed(1) : '–')} ${unit} on average (n=${n(t.n)}). The final landed ${esc(within(t.within))}.</p>`, '', `n=${n(t.n)} games with a closing total.`);
    const facts = (lg.facts || []).length ? section('Fun facts', `<ul class="small" style="display:grid;gap:6px;padding-left:18px">${lg.facts.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`) : '';
    const seasons = (lg.bySeason || []).length ? (() => { const td = 'class="n" style="padding:8px 5px"', cell = (rate, hit, of) => `<td ${td}>${p(rate)}<br><span class="tiny muted">${n(hit)}/${n(of)}</span></td>`,
        hasCover = lg.bySeason.some(r => r.cover), hasOver = lg.bySeason.some(r => r.over);
      return `<details class="more-box" data-box="vegas-seasons" style="margin-top:12px"><summary>Season by season</summary><p class="small muted" style="margin-bottom:6px">Favorite means the favorite won straight up. Each cell shows the rate, then hits/games.</p><div class="table-wrap"><table class="t" style="font-size:13px"><thead><tr><th style="padding:8px 5px">Season</th><th ${td}>Favorite</th>${hasCover ? `<th ${td}>Covered</th>` : ''}${hasOver ? `<th ${td}>Over</th>` : ''}</tr></thead><tbody>${lg.bySeason.map(r =>
        `<tr><td style="padding:8px 5px;white-space:nowrap">${esc(r.season)}</td>${cell((r.favorite || {}).pct, (r.favorite || {}).won, (r.favorite || {}).decided)}${!hasCover ? '' : r.cover ? cell(r.cover.pct, r.cover.favorite, r.cover.n) : `<td ${td}>–</td>`}${!hasOver ? '' : r.over ? cell(r.over.pct, r.over.over, r.over.n) : `<td ${td}>–</td>`}</tr>`).join('')}</tbody></table></div></details>`; })() : '';
    const counted = `<details class="more-box" data-box="vegas-notes" style="margin-top:12px"><summary>How this is counted</summary><div class="small" style="display:grid;gap:6px">${(lg.notes || []).map(x => `<p>${esc(x)}</p>`).join('')}${sources ? `<p class="muted">Closing lines from: ${esc(sources)} games.</p>` : ''}<p class="muted">Counted from the same stored finals and closing lines every best bet is graded with. Nothing here changes a play or the record.</p></div></details>`;
    return `${top}${chips}${fallback}${scope}${meaning}${kpis}${sizes}${cal}${atsSec}${totSec}${facts}${seasons}${counted}
      <p class="small muted" style="margin-top:14px">Entertainment only, 21+. This describes past games. It is not betting advice, and no pick is ever certain.</p>`;
  };

  views['first-quarter'] = async ({ stat } = {}) => {
    const { players } = await get('app/first-quarter-slate.json');
    const stats = [['rec', 'Receptions'], ['rushYds', 'Rushing yards'], ['recYds', 'Receiving yards']];
    const [selected] = stats.find(([key]) => key === stat) || stats[0];
    const filters = segLinks(stats.map(([key, title]) => [`#first-quarter/${key}`, title, key]), selected);
    const rows = [];
    const seen = new Set();
    for (const player of players) {
      if (seen.has(player.id)) continue;
      seen.add(player.id);
      const sample = player.averages[selected];
      if (sample) rows.push({ ...player, average: sample[0], count: sample[1] });
    }
    rows.sort((a, b) => b.average - a.average || b.count - a.count || a.name.localeCompare(b.name));
    const top = head('NFL', '1Q Player Stats', 'First-quarter regular-season averages for players on today’s and upcoming matchups. The Games column shows how many verified games went into each average.',
      '<a class="back" href="#games">← Games</a>');
    return `${top}<div class="toolbar">${filters}</div>${rows.length ?
      `<div class="card"><table class="t"><thead><tr><th scope="col">Player</th><th scope="col" class="n">1Q avg</th><th scope="col" class="n">Games</th></tr></thead>
      <tbody>${rows.map(row => `<tr><td><a href="#game/${esc(row.gameId)}#first-quarter"><b>${esc(row.name)}</b></a><br><span class="small muted">${esc(row.team)} · ${esc(whenShort(row.kickoff))}</span></td><td class="n">${esc(C.fixed(row.average, 1))}</td><td class="n">${row.count}</td></tr>`).join('')}</tbody></table></div>` :
      empty('No first-quarter stats available', 'Verified season averages will appear here when players on the slate have recorded games.')}`;
  };

  views.bonuses = async ({ stat } = {}) => {
    const { reports } = await get('app/contract-bonuses.json');
    const top = head('NFL', 'Contract Bonuses', 'Closest first by percentage of the season target reached. Amounts show what the listed milestone would add.',
      '<a class="back" href="#join">← Join &amp; tools</a>');
    const rows = reports.flatMap(report => report.bonuses.map(bonus => ({ ...bonus, report, progress: bonus.before / bonus.target })));
    if (!rows.length) return top + empty('No bonuses listed yet', 'Sourced NFL bonus snapshots will appear here.');
    const labels = [...new Set(rows.map(row => row.label))].sort();
    const selected = labels.includes(stat) ? stat : '';
    const filters = segLinks([['#bonuses', 'All stats', ''], ...labels.map(label => [`#bonuses/${encodeURIComponent(label)}`, label, label])], selected);
    const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 });
    const pct = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 1 });
    const showDate = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
    const cards = rows.filter(row => !selected || row.label === selected).sort((a, b) => b.progress - a.progress ||
      b.report.reportedOn.localeCompare(a.report.reportedOn) || a.report.player.localeCompare(b.report.player));
    return `${top}<div class="toolbar">${filters}</div>
      <div class="section grid two" aria-label="Bonuses, closest first">${cards.map(({ report, label, amount, before, target, progress }) => {
        const matchup = report.gamePage ? `<a href="#game/${esc(report.gameId)}#contract-bonuses">${esc(report.matchup)} ›</a>` : esc(report.matchup);
        const name = `<b>${esc(report.player)}</b>`;
        const player = report.playerPage === false ? name : `<a href="#player/NFL/${esc(report.athleteId)}">${name}</a>`;
        return `<article class="card"><div class="section-head"><h2>${esc(label)}</h2><b class="green num">${dollars.format(amount)}</b></div>
          <p>${player} <span class="small muted">${esc(report.team)}</span></p>
          <p class="small muted">${matchup} · ${esc(whenShort(report.kickoff))}</p>
          <p style="margin-top:10px"><b>${target - before} more needed</b> · ${before} of ${target}</p>
          <progress aria-label="${esc(label)} toward season target" value="${before}" max="${target}" style="width:100%;accent-color:var(--kookd)">${pct.format(progress)}</progress>
          <p class="small muted">${pct.format(progress)} of target · Pregame snapshot ${esc(showDate.format(new Date(report.reportedOn)))}</p>
          <p class="small" style="margin-top:8px"><a href="${esc(report.termsSource)}" target="_blank" rel="noopener">Reported terms ↗</a> · <a href="${esc(report.statsSource)}" target="_blank" rel="noopener">Season totals ↗</a></p></article>`;
      }).join('')}</div>`;
  };

  views.join = async () => `${head('Join', 'Get every play first', 'Free. 21+ only. Entertainment only.')}
    <div class="grid two join-cards"><div class="card join-card"><p class="eyebrow green">Free Kook'n Discord</p><h2>Plays land here first</h2><p class="small">Every posted play reaches Discord about 10–15 minutes before X, with its price, book and card. Results post there too.</p><p style="margin-top:12px"><a class="btn primary" href="https://discord.gg/ZnjubjsBPM" target="_blank" rel="noopener">Join the free Discord ↗</a></p></div>
      <div class="card join-card"><p class="eyebrow green">On X</p><h2>@keenkooks</h2><p class="small">The daily card, the morning recap and the wins and losses as they settle.</p><p style="margin-top:12px"><a class="btn" href="https://x.com/keenkooks" target="_blank" rel="noopener">Follow @keenkooks ↗</a></p></div></div>
    <div class="card" style="margin-top:14px"><p><b>How it works.</b> Every play is posted with the exact price and book before the game starts. Each one is graded at that posted price, win or lose, and stays on <a href="#record">Results</a>.</p></div>
    ${moreGroup('Your tools', `<a href="#start"><span><b>How to read a play</b><br><span class="small muted">Thirty seconds, plus the glossary</span></span><small>→</small></a>
      <a href="#saved"><span><b>Saved</b></span><small>${state.watchlist.length} saved →</small></a>
      <a href="#ticket"><span><b>My ticket</b><br><span class="small muted">Save and compare legs</span></span><small>${state.ticket.length} legs →</small></a>
      <a href="#first-quarter"><span><b>1Q player stats</b></span><small>→</small></a>
      <a href="#bonuses"><span><b>Contract bonuses</b><br><span class="small muted">Reported NFL incentives ranked by progress</span></span><small>→</small></a>
      <a href="#arbs"><span><b>Arb calculator</b><br><span class="small muted">Exact two-book stake math</span></span><small>→</small></a>
      <a href="#feedback"><span><b>Feedback</b></span><small>→</small></a>`)}`;
  views.more = async () => views.join();
  views.glossary = async () => views.start();
  views.start = async () => `<a class="back" href="#join">← Join &amp; tools</a>${head('Start here', 'How to read a best bet', 'Thirty seconds, then you know everything on the page.')}
    <div style="max-width:420px">${rail([{ id: 'example', kind: 'props', league: 'NFL', displayTitle: 'Player OVER 49.5 receiving yards', market: 'recYds', line: 49.5,
      direction: 'over', odds: -110, book: 'DraftKings', kickoff: '2099-09-13T17:00:00Z', status: 'active', cutoffOdds: -124,
      probabilityAtPublication: { chance: 0.56, breakEven: 0.524, calibrated: true }, ticketWhy: 'One saved reason for the play.', ticketBut: 'The first saved reason against it.' }], { sample: true })}</div>
      <div class="card" style="margin-top:24px"><ol style="margin:0;padding-left:18px;display:grid;gap:8px"><li><b>The price and book.</b> −110 at DraftKings is what we saw when we posted. Check your own book; prices move. The small line under it shows the latest price we saw and how far the play still holds.</li><li><b>My chance vs what the price needs.</b> I have it at 56.0%; −110 must win 52.4% of the time to avoid losing money. A best bet clears that bar.</li><li><b>Why and but.</b> One saved reason for the play and the first saved reason against it, never written on the page.</li><li><b>The play page.</b> Tap a ticket for the fair price, the chance gap and how we got the number.</li><li><b>Graded in public.</b> Settled plays go on the spike with a HIT, MISS or PUSH stamp. Every result stays on the Record.</li></ol></div>
    ${section('Two ways to use Kook\'n', `<div class="grid two"><div class="card"><p class="eyebrow green">The quick route</p><h3 style="margin-top:4px">Today’s plays</h3><p class="small" style="margin-top:4px">Open Today for the posted plays. Tap any slip for the full terms.</p><p style="margin-top:8px"><a class="btn small" href="#today">See Today →</a></p></div>
      <div class="card"><p class="eyebrow green">Do your own research</p><h3 style="margin-top:4px">Players</h3><p class="small" style="margin-top:4px">Each player’s book line, recent games and hit rates at that exact number, for the NFL, college football, the NBA and college hoops. Save players or lines for later.</p><p style="margin-top:8px"><a class="btn small" href="#research/players">Open Players →</a></p></div></div>`)}
    ${section('Inside the free Discord', `<div class="card"><p><b>Plays:</b> every play, usually 10–15 minutes before X.</p><p style="margin-top:6px"><b>Recaps:</b> results and the running record, every morning.</p><p style="margin-top:6px"><b>Bet slips:</b> paste a play, tag GamblyBot and it builds the slip for your book.</p><p style="margin-top:6px"><b>General chat:</b> games, questions and feedback. <b>Wins & Bad Beats:</b> wins and close misses.</p><p class="small muted" style="margin-top:6px">Research is not a best bet. A historical hit rate is not a promise. Check the exact line and price yourself.</p><p style="margin-top:10px"><a class="btn primary small" href="https://discord.gg/ZnjubjsBPM" target="_blank" rel="noopener">Join the Discord ↗</a></p></div>`)}
    ${section('Glossary', `<dl class="glossary card">
      <dt>Best Bet</dt><dd>An official straight on today’s card.</dd>
      <dt>Chef's Pick</dt><dd>My favorite straight on the card. See its record on the Results page.</dd>
      <dt>Daily Double</dt><dd>A two-leg ticket near even money.</dd>
      <dt>Research</dt><dd>Lines we track and grade but did not post. Useful context, not picks.</dd>
      <dt>Unit (u)</dt><dd>One standard stake. +1.00u means you won one stake; −1.00u means you lost one.</dd>
      <dt>What a price needs</dt><dd>How often a bet must win to avoid losing money at that price. At −110, that is 52.4%.</dd>
      <dt>Chance gap</dt><dd>Our chance minus how often the price needs to win, in percentage points.</dd>
      <dt>Our price</dt><dd>The odds that match our chance exactly. If a book pays more, the price may be worth a look.</dd>
      <dt>Closing line</dt><dd>The final number before kickoff. Beating it more often than not is the best early sign of real skill.</dd>
      <dt>Old price</dt><dd>The price we posted is older than our freshness limit. The play still counts at the posted price; check your book for today's.</dd>
      <dt>Fun ticket</dt><dd>A longshot parlay at a smaller stake, tracked separately from the record.</dd>
      <dt>The Climb</dt><dd>A $50 to $1,000 challenge. The Climb page tracks each step and its return.</dd>
</dl>`)}
    <p class="small">Times are Eastern.</p>
    <p class="small">Analytics: Cloudflare's cookie-free counter. Nothing personal is collected.</p>
    <p class="small"><a href="#record">Every published result →</a> · <a href="#feedback">Give feedback →</a></p>`;
  /* A saved best bet follows its own market on the board (same game, player, stat or market and side), same book first. */
  const pickChange = (saved, rows, now = Date.now()) => {
    if (Date.parse(saved.kickoff) <= now) return { state: 'started', text: 'Game started · saved quote is not live' };
    const okey = saved.okey || officialKey(saved);
    const live = rows.filter(r => officialKey(r) === okey && r.state === 'open' && isNum(Number(r.odds)) && now - Date.parse(r.observedAt) >= 0 && now - Date.parse(r.observedAt) <= 4 * 3600000)
      .sort((a, b) => Number(bookLabel(b.book) === bookLabel(saved.book)) - Number(bookLabel(a.book) === bookLabel(saved.book)) || Number(Number(b.line) === Number(saved.line)) - Number(Number(a.line) === Number(saved.line)) || Date.parse(b.observedAt) - Date.parse(a.observedAt));
    const current = live[0];
    if (!current) return { state: 'unavailable', text: 'No fresh matching quote · check your book' };
    const moved = Number(current.line) !== Number(saved.line) || Number(current.odds) !== Number(saved.odds) || bookLabel(current.book) !== bookLabel(saved.book);
    return { state: moved ? 'changed' : 'same', text: moved ? 'Changed since you saved it' : 'Same as your saved quote', current };
  };
  views.saved = async () => {
    const [lines, every, todayS] = await Promise.all([lineData('ALL'), allPicks(), maybe('app/today.json')]);
    if (todayS) indexGames(todayS);
    const rows = (lines || {}).lines || [];
    const byId = new Map(every.map(p => [p.id, p]));
    /* Spread rows carry their side in `side`; saved lines key on it so the two sides never match each other. */
    const sidedRows = rows.map(r => r.direction || !r.side ? r : { ...r, direction: r.side });
    const priceText = r => r && r.odds != null ? `${oddsText(r.odds)}${r.line != null ? ` at ${r.line}` : ''} ${bookLabel(r.book) || ''}`.trim() : '–';
    return `<a class="back" href="#join">← Join &amp; tools</a>${head('Saved', 'Your saved lines, players and games', 'Stored only in this browser. No account, no alerts. Up to 100.')}
      ${state.watchlist.length ? `<div class="receipts">${state.watchlist.map(s => { const isPick = String(s.key || '').startsWith('pick:');
        const pick = isPick ? byId.get(s.pickId || String(s.key).slice(5)) : null;
        const pvm = pick ? pickVM(pick) : null;
        const c = !lines && !(pick && pick.result) ? { state: 'unchecked', text: "Couldn't re-check prices right now" } : pick && pick.result ? { state: 'settled', text: `${pvm.status}${pick.resultDetail ? ` · ${pick.player || String(pick.title || '').split(/\s+(?:OVER|UNDER)\s+/i)[0]} · ${pick.resultDetail}` : pick.actual ? ` · ${typeof pick.actual === 'string' ? pick.actual : ''}` : ''}` }
          : pick && (C.isParlay(pick) || Date.parse(pick.kickoff) <= Date.now()) ? { state: 'reference', text: Date.parse(pick.kickoff) <= Date.now() ? 'Waiting on result' : 'Tracked as posted' }
            : isPick ? (() => { const pc = pickChange(s, rows); return pvm && pvm.mode !== 'open' ? { ...pc, text: `${pvm.status} · ${pc.text.replace('since you saved it', 'since posted')}` } : { ...pc, text: pc.text.replace('since you saved it', 'since posted') }; })() : P.changes(s, sidedRows);
        const kind = isPick ? (pvm ? { best: 'Best bet', fun: 'Fun ticket', climb: 'Climb' }[pvm.kind] : 'Best bet') : s.type === 'line' ? 'Line' : s.type === 'player' ? 'Player' : s.type === 'game' ? 'Game' : 'Saved';
        const href = isPick && s.pickId ? `#pick/${encodeURIComponent(s.pickId)}` : /^#(player|game)\//.test(s.href) ? s.href : '#today';
        return `<div class="receipt" style="grid-template-columns:40px minmax(0,1fr) auto"><span class="r-mark open">★</span><div><b><a href="${esc(href)}" class="plain-link">${esc(niceTitle(s.title))}</a></b><span>${esc(kind)}${s.league ? ` · ${esc(s.league)}` : ''} · ${esc(c.text)}</span>
          ${s.type === 'line' || (isPick && !['settled', 'reference'].includes(c.state)) ? `<span>${isPick ? 'Posted' : 'When saved'}: ${esc(priceText(s))}${s.observedAt ? ` · ${esc(ago(s.observedAt))}` : ''}</span><span>Latest: ${c.state === 'unchecked' ? 'not re-checked · <button type="button" class="linkish" data-retry>Try again</button>' : c.current ? esc(priceText(c.current)) : 'no fresh quote · check your book'}</span>` : ''}</div>
          <button type="button" class="btn small" data-unsave="${esc(s.key)}" aria-label="Remove ${esc(s.title)}">Remove</button></div>`; }).join('')}</div>`
      : empty('Nothing saved yet', 'Tap ☆ Save on a best bet, a research row, a player page or a game page.', 'check')}`;
  };
  views.ticket = async () => {
    const rows = await ticketRows();
    const st = state.stake;
    return `<a class="back" href="#join">← Join &amp; tools</a>${head('My ticket', 'A personal draft', 'It stays on this device. It is not a pick and never enters the record. Compare each line with our projection, then open your sportsbook. Prices are re-checked against the board every time you open it.')}
      ${rows.length ? `<div class="receipts">${rows.map((r, i) => `<div class="receipt" style="grid-template-columns:40px minmax(0,1fr) auto"><span class="r-mark ${r.missing || r.closed ? 'miss' : r.changed ? 'push' : 'open'}" aria-hidden="true">${i + 1}</span><div><b>${esc(niceTitle(r.title || r.player))}${r.unchecked ? '' : r.missing ? ' <span class="badge warn">Gone</span>' : r.started ? ' <span class="badge warn">Started</span>' : r.closed ? ' <span class="badge warn">Closed</span>' : r.changed ? ' <span class="badge warn">Price changed</span>' : ''}</b>
          <span>${esc(oddsText(r.odds))} ${esc(bookLabel(r.book) || '')} · ${esc(whenShort(r.kickoff))}${r.changed ? ` · was ${esc(oddsText(r.previous.odds))}${bookLabel(r.previous.book) !== bookLabel(r.book) ? ` ${esc(bookLabel(r.previous.book) || '')}` : ''}${Number(r.previous.line) !== Number(r.line) ? ` at ${esc(r.previous.line)}, now at ${esc(r.line)}` : ''}` : ''}${r.missing ? ' · no longer on the board' : ''}</span>${(() => {
            const c = C.compareTicketLeg ? C.compareTicketLeg(r) : null;
            if (!c) return '';
            return `<p class="small" style="margin-top:8px">Our projection: <b>${c.projection == null ? 'unavailable' : esc(C.fixed(c.projection))}</b> · Book line: <b>${r.line == null ? 'not supplied' : esc(r.line)}</b></p>
              ${r.hold ? `<p class="small muted">${esc(r.hold)}</p>` : ''}
              <p class="small muted">${c.needed == null ? 'Current price needs rechecking.' : `Price needs ${(100 * c.needed).toFixed(1)}% to break even.`} ${c.chance == null ? 'Estimated EV unavailable: no validated chance for this current quote.' : `Our estimated chance ${(100 * c.chance).toFixed(1)}% · estimated return ${c.ev >= 0 ? '+' : ''}${(100 * c.ev).toFixed(1)}% per unit risked. Model estimate, not a guarantee.`}</p>
              ${c.bookUrl ? `<p style="margin-top:8px"><a class="btn small" href="${esc(c.bookUrl)}" target="_blank" rel="noopener noreferrer">Open ${esc(bookLabel(r.book))} ↗</a></p>` : ''}`;
          })()}</div>
          <span class="btn-row" style="justify-content:flex-end">${r.changed ? `<button type="button" class="btn small" data-accept="${esc(r.id)}">Accept</button>` : ''}<button type="button" class="btn small" data-remove-leg="${i}" aria-label="Remove ${esc(r.title || 'leg')}">Remove</button></span></div>`).join('')}</div>
        ${section('Stake', `<div class="card"><div class="toolbar">${seg('stakeMode', [['units', 'Units'], ['money', 'Dollars']], st.mode)}</div>
          <div class="arb-form"><label>Stake${st.mode === 'units' ? ' (units)' : ' ($)'}<input class="search" type="number" min="0" step="0.5" inputmode="decimal" data-stake="amount" value="${esc(st.amount)}"></label>${st.mode === 'units' ? `<label>Dollars per unit<input class="search" type="number" min="0" step="1" inputmode="decimal" data-stake="unit" value="${esc(st.unit)}"></label>` : ''}</div>
          <div id="ticket-summary" style="margin-top:12px">${ticketSummary(rows)}</div><p class="small muted" style="margin-top:8px">Book links open the sportsbook, not a prefilled slip. Add the exact legs there and verify its final price. No combined EV is estimated for this draft.</p>
          <div class="btn-row" style="margin-top:12px"><button type="button" class="btn" data-copy-ticket>Copy ticket text</button><button type="button" class="btn" data-clear-ticket>Clear ticket</button></div></div>`)}`
      : empty('Your ticket is empty', 'Add priced lines from the <a href="#research/lines">research board</a> with + Ticket, or choose a side from <a href="#today?sport=NBA">NBA player lines</a>.', 'check')}`;
  };
  views.arbs = async () => {
    const a = state.arb;
    return `<a class="back" href="#join">← Join &amp; tools</a>${head('Arb calculator', 'Two books, every outcome covered', 'Exact stake math, with the catches left in. Time-sensitive arb candidates go to the free Discord, never to this page. An arb candidate is never a best bet and never enters the record.')}
      <div class="card"><div class="arb-form"><label>Side A American odds<input class="search" type="text" inputmode="text" pattern="[-+]?[0-9]*" autocomplete="off" value="${esc(a.first)}" data-arb="first"></label><label>Side B American odds<input class="search" type="text" inputmode="text" pattern="[-+]?[0-9]*" autocomplete="off" value="${esc(a.second)}" data-arb="second"></label><label>Total bankroll ($)<input class="search" type="number" min="0.01" step="0.01" inputmode="decimal" value="${esc(a.bankroll)}" data-arb="bankroll"></label></div>
      <div id="arb-summary" aria-live="polite">${arbSummary(arbFor(a))}</div></div>
      ${section('The rules', `<div class="card"><ol style="margin:0;padding-left:18px;display:grid;gap:8px"><li><b>Exact means exact.</b> Same event, market, period and line. A middle is not an arb.</li><li><b>Both bets must still exist.</b> A price can disappear before the second bet is accepted.</li><li><b>Settlement rules must match.</b> Voids, limits, account restrictions and different house rules can break the math.</li><li><b>No bets placed for you.</b> Kook'n never touches a sportsbook account or places a bet.</li></ol></div>`)}
      <div class="card on-felt"><p class="small"><b>Entertainment and calculation only.</b> This calculator does not know whether either price is available to you. Verify the exact event, market, line, period, price, limits and settlement rules in both apps before doing anything.</p></div>`;
  };
  views.lab = async () => views.record({ tab: 'official' });
  views.climb = async route => views.record({ ...(route || {}), tab: 'climb', standalone: true });
  /* Keep old bookmarks working without publishing private timing and health pages. */
  /* Saved review notes sometimes carry a raw list such as "[23, 25, 26]"; read it as "23, 25 and 26". */
  const plainList = text => String(text ?? '').replace(/\[\s*(-?[\d.]+(?:\s*,\s*-?[\d.]+)*)\s*\]/g, (_, list) => {
    const items = list.split(',').map(x => x.trim()).filter(Boolean);
    return items.length > 1 ? `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}` : items.join('');
  });
  views.pickNotes = (pick, showNotes, why, tape, prose) => {
    const host = (url, i) => { try { return new URL(url).hostname.replace(/^www\./, ''); } catch (_) { return `Source ${i + 1}`; } };
    const sourceLink = (url, i) => `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(host(url, i))} ↗</a>`;
    const sources = (pick.sources || []).filter(url => /^https:\/\//.test(url));
    const facts = showNotes ? (pick.sourceFacts || []).filter(({ url }) => sources.includes(url)) : [];
    const remaining = sources.filter(url => !facts.some(fact => fact.url === url));
    const notes = showNotes && (why || pick.risk || facts.length) ? tape('Why I played it', `<div class="card">
      ${why ? `<p>${esc(plainList(prose(why)))}</p>` : ''}
      ${facts.length ? `<h3 class="small" style="margin-top:14px">What I checked</h3><ul class="steps">${facts.map(({ fact, url }, i) => `<li>${esc(plainList(fact))} ${sourceLink(url, i)}</li>`).join('')}</ul>` : ''}
      ${pick.risk ? `<h3 class="small" style="margin-top:14px">What could beat it</h3><p>${esc(plainList(prose(pick.risk)))}</p>` : ''}
      ${pick.reasoning?.historyNote ? `<p class="small muted" style="margin-top:6px">${esc(pick.reasoning.historyNote)}</p>` : ''}
    </div>`) : '';
    return { notes, sourceLinks: remaining.length ? `<p class="small muted" style="margin-top:14px">Sources: ${remaining.map(sourceLink).join(' · ')}</p>` : '' };
  };

  views.schedule = async () => views.more();
  views.status = async () => views.more();
  views.feedback = async () => `<a class="back" href="#join">← Join &amp; tools</a>${head('Feedback', 'What helped, what got in the way', 'Your note stays here until you copy and send it privately on Discord.')}
    <div class="card"><div class="arb-form"><label>Area<select id="fb-area" class="select"><option>Today / best bets</option><option>Research</option><option>Games / scores</option><option>Record</option><option>Saved / ticket</option><option>Discord</option><option>Something else</option></select></label>
      <label>Experience<select id="fb-rating" class="select"><option>Useful</option><option>Confusing</option><option>Something broke</option><option>Feature idea</option></select></label></div>
      <label class="sr" for="fb">Your feedback</label><textarea id="fb" class="search" rows="5" maxlength="1200" style="min-height:120px;margin-top:10px" placeholder="What were you trying to do?"></textarea>
      <label class="small" style="display:flex;gap:8px;align-items:center;margin-top:8px"><input type="checkbox" id="fb-usage"> Include my page-visit counts (section names only)</label>
      <div class="btn-row" style="margin-top:10px"><button type="button" class="btn primary" data-prepare-feedback>Prepare message</button></div>
      <p class="small muted" style="margin-top:8px">Counts stay in this browser and contain no player names, searches or account details. Don't include account or payment details.</p>
      <div id="fb-out" aria-live="polite" style="margin-top:10px"></div></div>`;
  views.calendarModel = cal;
  return views;
});
