'use strict';

const dollars = new Intl.NumberFormat('en-US', {style: 'currency', currency: 'USD'});
const money = cents => dollars.format(cents / 100);
const eastern = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/New_York', month: 'short', day: 'numeric',
  hour: 'numeric', minute: '2-digit', timeZoneName: 'short'
});
const byId = id => document.getElementById(id);
const set = (id, value) => { byId(id).textContent = value; };

const price = odds => odds > 0 ? `+${odds}` : String(odds).replace('-', '−');
/* Route tags show whole dollars so every number fits; exact cents stay in the balances and step history. */
const short = cents => `$${Math.round(cents / 100).toLocaleString('en-US')}`;
const dayLabel = iso => new Date(`${iso}T12:00:00Z`).toLocaleDateString('en-US', {month: 'short', day: 'numeric', timeZone: 'UTC'}).toUpperCase();
const SVG_NS = 'http://www.w3.org/2000/svg';

/* The house, in build order. Each slot is one or more shapes; `fill` shapes take the baked colour, `ice` lines
   are piped icing. Slots are shared out over the run's pieces, so a shorter run still builds the whole house. */
const brick = (x, y) => `<rect class="fill" x="${x}" y="${y}" width="71" height="35" rx="5"/>`
  + `<path class="ice" d="M${x + 8} ${y + 7} h55" stroke-width="3.5" stroke-linecap="round" stroke-dasharray="0.1 9"/>`;
const SLOTS = [
  brick(71, 253), brick(144.5, 253), brick(218, 253),
  brick(71, 216), brick(144.5, 216), brick(218, 216),
  brick(71, 179), brick(144.5, 179), brick(218, 179),
  `<path class="fill" d="M156 289 V252 a24 24 0 0 1 48 0 V289 Z"/><path class="ice" d="M163 289 V253 a17 17 0 0 1 34 0 V289" fill="none" stroke-width="3"/><circle class="ice" cx="194" cy="268" r="2.5" stroke-width="3"/>`,
  `<circle class="fill" cx="180" cy="243" r="9"/><path class="ice" d="M180 234 v18 M171 243 h18" stroke-width="3" stroke-linecap="round"/>`,
  `<circle class="fill" cx="107" cy="214" r="16"/><path class="ice" d="M91 214 h32 M107 198 v32" stroke-width="3" stroke-linecap="round"/>`,
  `<circle class="fill" cx="253" cy="214" r="16"/><path class="ice" d="M237 214 h32 M253 198 v32" stroke-width="3" stroke-linecap="round"/>`,
  `<path class="fill" d="M44 186 L180 72 L180 100 L70 194 Z"/>`,
  `<path class="fill" d="M316 186 L180 72 L180 100 L290 194 Z"/>`,
  `<path class="fill white" d="M44 186 q6 12 12 4 q6 10 12 2 q6 9 12 0 L180 100 L180 92 L52 196 Z M316 186 q-6 12 -12 4 q-6 10 -12 2 q-6 9 -12 0 L180 100 L180 92 L308 196 Z"/>`,
  `<rect class="fill" x="236" y="96" width="26" height="40" rx="3"/><path class="ice" d="M238 102 h22" stroke-width="4" stroke-linecap="round"/>`,
  `<circle class="fill gum1" cx="112" cy="148" r="7"/><circle class="fill gum2" cx="146" cy="120" r="7"/><circle class="fill gum3" cx="214" cy="120" r="7"/><circle class="fill gum1" cx="248" cy="148" r="7"/>`,
  `<path class="cane" d="M140 289 V262 a7 7 0 0 1 14 0" fill="none" stroke-width="5" stroke-linecap="round"/><path class="cane" d="M220 289 V262 a7 7 0 0 0 -14 0" fill="none" stroke-width="5" stroke-linecap="round"/>`,
  `<path class="fill white" d="M60 292 q30 -9 60 0 q30 -9 60 0 q30 -9 60 0 q30 -9 60 0 v6 H60 Z"/>`,
];
// Draw order: chimney behind the roof, then walls, roof, icing, details.
const Z = [16, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 18, 19];
const STAR = 'M180 30 l5.6 11.4 12.6 1.8 -9.1 8.9 2.2 12.5 -11.3 -5.9 -11.3 5.9 2.2 -12.5 -9.1 -8.9 12.6 -1.8 Z';

function drawBuild(route, run) {
  const box = byId('house');
  if (!route || !route.steps || !route.steps.length) { byId('plan-title').closest('.plan').hidden = true; return; }
  const steps = route.steps;
  const reached = steps[steps.length - 1].after >= route.goalCents;
  const star = reached ? steps[steps.length - 1] : null;
  const pieces = reached ? steps.slice(0, -1) : steps;
  const total = reached ? steps.length : Math.max(steps.length + 1, 16);
  const kindOf = i => (pieces[i] ? pieces[i].kind : 'gone');
  const slotPiece = s => Math.floor(s * (total - 1) / SLOTS.length);
  set('bake-run', run);
  set('bake-goal', short(route.goalCents));
  const baked = steps.filter(s => s.kind === 'win').length;
  set('bake-count', `${baked} of ${total}`);
  const open = steps.find(s => s.kind === 'open');
  set('bake-oven', open ? short(open.after) : '—');
  set('bake-star', star ? dayLabel(star.day).replace(/^(\w)(\w+)/, (_, a, b) => a + b.toLowerCase()) : '—');
  const shapes = Z.map(s => `<g class="piece ${kindOf(slotPiece(s))}" data-piece="${slotPiece(s)}">${SLOTS[s]}</g>`).join('');
  const starState = star ? (star.kind === 'win' ? 'win' : 'plan') : 'plan';
  box.innerHTML = `<svg viewBox="0 0 360 312" role="img"><ellipse cx="180" cy="300" rx="168" ry="11" fill="#3a271b"/>`
    + `${shapes}<g class="star ${starState}" data-piece="${total - 1}"><path d="${STAR}" stroke-width="2"/></g>`
    + `<text class="goal-tag" x="204" y="48">${short(route.goalCents)}</text></svg>`;
  const list = byId('recipe');
  list.replaceChildren(...steps.map((s, i) => {
    const li = document.createElement('li');
    const isStar = i === steps.length - 1 && reached;
    li.className = `${s.kind}${isStar ? ' star' : ''}`;
    const icon = s.kind === 'win' ? '✓' : s.kind === 'open' ? '♨' : s.kind === 'loss' ? '✗' : s.kind === 'cashout' ? '$' : isStar ? '★' : '○';
    const day = s.kind === 'open' ? 'Tonight' : dayLabel(s.day);
    const what = s.kind === 'win' ? `Baked · ${price(s.odds)}` : s.kind === 'open' ? `In the oven · ${price(s.odds)}`
      : s.kind === 'loss' ? 'Burnt' : s.kind === 'cashout' ? 'Cashed out' : s.kind === 'push' ? 'Push' : isStar ? `Star · ${price(s.odds)}` : `Plan · ${price(s.odds)}`;
    li.innerHTML = `<span class="i">${icon}</span><span class="day">${day}</span><span class="what">${what}</span><span class="amt">${short(s.kind === 'loss' ? 0 : s.after)}</span>`;
    const piece = isStar ? total - 1 : i;
    const mark = on => box.querySelectorAll(`[data-piece="${piece}"]`).forEach(g => g.classList.toggle('hl', on));
    li.addEventListener('mouseenter', () => mark(true));
    li.addEventListener('mouseleave', () => mark(false));
    return li;
  }));
  const plan = steps.filter(s => s.kind === 'plan');
  const finish = steps[steps.length - 1];
  const parts = [];
  if (plan.length) {
    parts.push(`${plan.length} more ${plan.length === 1 ? 'win puts' : 'wins put'} the star on at ${short(finish.after)}${finish.odds !== route.planOdds ? `, and the last one only needs ${price(finish.odds)}` : ''}.`);
    parts.push(`The plan bakes at about ${price(route.planOdds)} a step and leaves ${route.passDays} pass ${route.passDays === 1 ? 'day' : 'days'}, so a piece only goes in on a strong spot. Plan dates shift as days pass.`);
  } else if (reached && baked === steps.length) {
    parts.push('The house is finished. Merry Christmas.');
  }
  parts.push('Paper money. One miss and the house crumbles.');
  set('remaining', parts.join(' '));
}

function render({run = 1, balance, wins, losses, pushes, current, history, closed, passToday, route}) {
  set('balance', money(balance));
  set('record', [wins, losses, ...(pushes ? [pushes] : [])].join('–'));
  set('step-label', `Run ${run}`);
  drawBuild(route, run);
  if (current) {
    const piece = byId('ticket').content.cloneNode(true);
    const fill = (selector, value) => { piece.querySelector(selector).textContent = value; };
    set('step-label', `Run ${run} · Step ${current.step}`);
    set('slip-title', current.selection);
    const gameStarted = Date.now() >= Date.parse(current.startsAt);
    set('status', gameStarted ? 'Awaiting verified final' : `Starts ${eastern.format(new Date(current.startsAt))}`);
    fill('.matchup', current.matchup || '');
    if (current.legs) {
      const list = piece.querySelector('.legs');
      list.hidden = false;
      for (const leg of current.legs) {
        const li = document.createElement('li');
        li.textContent = `${leg.selection} · ${leg.matchup} · ${eastern.format(new Date(leg.startsAt))}`;
        list.append(li);
      }
    }
    fill('.price', `${price(current.odds)} · ${current.book}`);
    fill('.quote', `Price checked ${eastern.format(new Date(current.checkedAt))}`);
    const open = piece.querySelector('.betlink');
    if (!gameStarted && /^https:\/\/sportsbook\.draftkings\.com\//.test(current.slipUrl || '')) {
      open.href = current.slipUrl;
      open.textContent = current.book === 'DraftKings' ? 'Open in DraftKings ↗' : 'Same line at DraftKings ↗';
      open.hidden = false;
    }
    fill('.risk', money(current.balance));
    fill('.return', money(current.winReturn));
    fill('.reason', current.reason);
    if (current.countercase) fill('.risk-note', current.countercase);
    else {
      piece.querySelector('.risk-note').previousElementSibling.remove();
      piece.querySelector('.risk-note').remove();
    }
    for (const source of current.sources || []) {
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.textContent = source.label;
      a.href = source.url;
      li.append(a);
      piece.querySelector('.sources').append(li);
    }
    byId('ticket').after(piece);
  } else {
    set('slip-title', closed ? 'Run complete' : passToday ? 'Pass for now' : 'Next play pending');
    set('status', closed ? 'See the final paper results below.' : passToday || 'The next verified play will appear here.');
  }

  for (const step of history.slice().reverse()) {
    const li = document.createElement('li');
    const label = document.createElement('span');
    label.textContent = `Run ${step.run ?? 1} · Step ${step.step} · ${step.selection}`;
    const withdrawn = step.result === 'withdrawn';
    const result = document.createElement(withdrawn || step.legs ? 'span' : 'a');
    if (withdrawn) {
      result.textContent = `SWAPPED BEFORE THE GAME · ${money(step.after)} carried forward`;
      if (step.legs) label.append(document.createElement('br'), step.legs.map(leg => leg.selection).join(' + '));
    } else if (step.legs) {
      result.textContent = step.result === 'cashout' ? `CASHED OUT · ${money(step.after)} carried forward`
        : `${step.result.toUpperCase()} · ${money(step.after)}`;
      for (const leg of step.legs) {
        const a = document.createElement('a');
        a.href = leg.resultUrl;
        a.textContent = `${leg.selection} · ${leg.result.toUpperCase()} · ${leg.score}`;
        label.append(document.createElement('br'), a);
      }
    } else {
      result.href = step.resultUrl;
      result.textContent = `${step.result.toUpperCase()} · ${step.score} · ${money(step.after)}`;
    }
    li.append(label, result);
    byId('history').append(li);
  }
  byId('empty').hidden = history.length > 0;
}

fetch('../data/app/secret-santa.json', {cache: 'no-cache'})
  .then(response => {
    if (!response.ok) throw new Error('Card unavailable');
    return response.json();
  })
  .then(render)
  .catch(() => { set('slip-title', 'Card unavailable'); set('status', 'Refresh to retry.'); });
