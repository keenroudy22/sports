'use strict';
/* Typing in a search box (owner, Dec 4): "it'll miss a letter". The results redraw while the reader types, so the
   box itself has to stay on the page, and the redraw has to stay quick. */
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');

globalThis.KRCore = require('../site/core.js');
globalThis.KRLive = require('../site/live.js');
globalThis.KRPersonal = require('../site/personal.js');
global.document = { querySelector: () => null };
const app = require('../site/app.js');
delete global.document;

/* Just enough of a page to move nodes around: a test page is a tree of [id, className, children]. */
class Node {
  constructor(id = '', className = '', children = []) { this.id = id; this.className = className; this.dataset = {}; this.childNodes = []; this.value = ''; this.parentNode = null; this.append(...children); }
  get parentElement() { return this.parentNode; }
  append(...nodes) { for (const n of nodes) { n.remove(); n.parentNode = this; this.childNodes.push(n); } }
  remove() { if (this.parentNode) { this.parentNode.childNodes.splice(this.parentNode.childNodes.indexOf(this), 1); this.parentNode = null; } }
  put(offset, nodes) { for (const n of nodes) n.remove(); const list = this.parentNode.childNodes; list.splice(list.indexOf(this) + offset, 0, ...nodes); for (const n of nodes) n.parentNode = this.parentNode; }
  before(...nodes) { this.put(0, nodes); }
  after(...nodes) { this.put(1, nodes); }
  all() { return this.childNodes.flatMap(n => [n, ...n.all()]); }
  contains(node) { return this === node || this.all().includes(node); }
  querySelector(selector) { return this.all().find(n => n.id === selector.slice(1)) || null; }
  focus() { global.document.activeElement = this; }
  setSelectionRange(a) { this.selectionStart = a; }
  set innerHTML(make) { [...this.childNodes].forEach(n => n.remove()); this.append(...make()); }
}
const page = (label, value) => () => {
  const box = new Node('cq', 'search'); box.dataset.input = 'pq'; box.value = value;
  return [new Node(`head-${label}`), new Node('', `toolbar ${label}`, [new Node('', 'grow', [box]), new Node(`stat-${label}`)]), new Node(`rows-${label}`)];
};
const onPage = run => {
  const before = { document: global.document, CSS: global.CSS };
  global.document = { activeElement: null, createElement: () => new Node() };
  global.CSS = { escape: String };
  try { run(); } finally { for (const [k, v] of Object.entries(before)) { if (v === undefined) delete global[k]; else global[k] = v; } }
};
const names = view => view.all().map(n => n.id || n.className);

test('the box someone is typing in stays put, letters and all, while everything around it is redrawn', () => onPage(() => {
  const view = new Node('view'); view.innerHTML = page('one', '');
  const box = view.querySelector('#cq'); box.focus();
  box.value = 'jacks';                                 // Typed while the results for "jac" were still being built.
  assert.equal(app.swapView(view, page('two', 'jac')), true);
  assert.equal(view.querySelector('#cq'), box, 'the same box, so the phone keyboard stays open');
  assert.equal(box.value, 'jacks', 'a late redraw never takes letters back');
  assert.equal(global.document.activeElement, box);
  assert.deepEqual(names(view), ['head-two', 'toolbar two', 'grow', 'cq', 'stat-two', 'rows-two'], 'everything else is the new page, in order, once');
}));

test('a page with a different shape is swapped whole and the words come along', () => onPage(() => {
  const view = new Node('view'); view.innerHTML = page('one', '');
  const box = view.querySelector('#cq'); box.focus(); box.value = 'boise'; box.selectionStart = 3;
  const flat = () => { const next = new Node('cq', 'search'); next.value = 'boi'; return [next, new Node('rows-flat')]; };
  app.swapView(view, flat);
  const next = view.querySelector('#cq');
  assert.notEqual(next, box);
  assert.deepEqual([next.value, next.selectionStart, global.document.activeElement === next], ['boise', 3, true]);
}));

test('with nobody typing, the page is simply replaced', () => onPage(() => {
  const view = new Node('view'); view.innerHTML = page('one', '');
  assert.equal(app.swapView(view, page('two', '')), false);
  assert.deepEqual(names(view), ['head-two', 'toolbar two', 'grow', 'cq', 'stat-two', 'rows-two']);
}));

test('a redraw never measures charts inside closed folds', () => {
  const source = fs.readFileSync('site/app.js', 'utf8');
  assert.match(source, /const sideScroll = soft \? \[[^\]]+\]\.map\(e => e\.closest\('details:not\(\[open\]\)'\) \? 0 : e\.scrollLeft\)/,
    'reading the scroll position of 354 hidden charts froze the NFL players page for a second on every pause in typing');
});
