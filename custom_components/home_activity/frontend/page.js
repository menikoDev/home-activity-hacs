// Home Activity: the page. Data comes from the integration and from the history of Home Assistant.
import * as keys from './keys.js';
import { Photos } from './photos.js';
import { FILTER, build, inside, midnight, plusDays, total } from './day.js';
import { draw } from './lanes.js';
import { dayName, esc, hm, hms, long, size } from './words.js';
import { KeyPanel } from './keypanel.js';
import { STYLE } from './style.js';

const I = (d) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="${d}"/></svg>`;
const PLAY = I('M8 5v14l11-7z'), STOP = I('M6 5h4v14H6zM14 5h4v14h-4z'), MENU = I('M3 6h18v2H3zM3 11h18v2H3zM3 16h18v2H3z');
const SHIELD = I('M12 1 3 5v6c0 5.6 3.8 10.7 9 12 5.2-1.3 9-6.4 9-12V5zm-1.5 16L6.5 13l1.4-1.4 2.6 2.6 6-6 1.4 1.4z'), REC = I('M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14z'), CAM = I('M4 5h4l2-2h4l2 2h4a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2zm8 3a5 5 0 1 0 0 10 5 5 0 0 0 0-10z');
const HTML = `<div class="r"><div class="top"><button class="menu" type="button" aria-label="Menu">${MENU}</button><h1>Home Activity</h1><button class="btn q lk" type="button"></button>
<div class="pick" role="group" aria-label="Day"><button class="prev" type="button" aria-label="Day before">‹</button><span class="day"></span><button class="next" type="button" aria-label="Day after">›</button></div>
<div class="pick flt" role="group" aria-label="Show"><button type="button" data-f="all">All</button><button type="button" data-f="photo">Photos</button><button type="button" data-f="door">Doors</button><button type="button" data-f="away">Nobody home</button></div></div>
<div class="card bar"><p class="state" role="status"></p><button type="button" class="tg" data-s="photos">${CAM}<span>Photos</span></button><button type="button" class="tg" data-s="guard">${SHIELD}<span>Guard</span></button><button type="button" class="tg rec" data-s="record">${REC}<span>Photos now</span></button></div>
<div class="card lock keybox" hidden></div>
<div class="main"><div class="left"><div class="card now"><div><div class="pic"></div><div class="cams" role="group" aria-label="Camera"></div><div class="ctl"><button class="play" type="button" aria-label="Play">${PLAY}</button><input class="pos" type="range" min="0" value="0" aria-label="Photo"><output class="cnt"></output></div></div>
<div class="about"><b class="what"></b><p class="why"></p><h2>Where, at <span class="at"></span></h2><div class="plan"></div><p class="sum eyes" style="margin:10px 0 0"></p></div></div>
<div class="card"><h2>The day</h2><p class="sum total"></p><div class="lanes"></div><div class="key"><span><i style="--c:#6ea8f5"></i>motion</span><span><i style="--c:#ffd36b"></i>photos</span><span><i style="--c:#ff9d7a"></i>door open</span><span><i style="--c:#c9a2ff"></i>asleep</span><span><i style="--c:#5fd0b5"></i>camera on</span><span><i style="--c:#46557f"></i>nobody home</span></div></div></div>
<div class="card"><h2 class="lh">Events</h2><div class="scroll list"></div></div></div><p class="dim foot"></p></div>`;

class HomeActivityPage extends HTMLElement {
  constructor() {
    super(); this.attachShadow({ mode: 'open' }); this.shadowRoot.innerHTML = `<style>${STYLE}</style>${HTML}`;
    // Home Assistant sets hass, narrow, route and panel on this element: those names are taken
    this.offset = 0; this.filter = 'all'; this.cur = null; this.i = 0; this.at = 0; this.key = null; this.token = 0;
    this.photos = new Photos(async (path) => { const r = await this._hass.fetchWithAuth('/api/home_activity/photo/' + path); if (!r.ok) throw Error(r.status === 404 ? 'This photo is not there any more' : r.status === 502 ? 'The cloud does not answer. Try again later' : 'Home Assistant answered ' + r.status); return r.arrayBuffer(); });
    const $ = (q) => this.shadowRoot.querySelector(q), on = (q, t, f) => $(q).addEventListener(t, f); this.$ = $;
    this.keyPanel = new KeyPanel($('.keybox'), async (key, pub, replace) => { if (pub) this.info = await this._hass.callWS({ type: 'home_activity/set_key', public: pub, ...(replace ? { replace: true } : {}) }); await keys.save(key); this.unlock(key); }, () => this.showKey(false));
    on('.menu', 'click', () => this.dispatchEvent(new CustomEvent('hass-toggle-menu', { bubbles: true, composed: true })));
    on('.lk', 'click', async () => { if (this.key) { await keys.forget(); this.unlock(null); } else this.showKey(true); });
    on('.prev', 'click', () => this.go(-1)); on('.next', 'click', () => this.go(1));
    on('.flt', 'click', (e) => { const b = e.target.closest('[data-f]'); if (b) { this.stop(); this.filter = b.dataset.f; this.draw(); } });
    on('.bar', 'click', (e) => { const b = e.target.closest('[data-s]'); if (b && this.info) this._hass.callService('switch', 'toggle', { entity_id: this.info.entities[b.dataset.s] }).catch(() => this.note('Did not work')); });
    on('.list', 'click', (e) => { const b = e.target.closest('.ev'); if (!b) return; this.pick(this.day.list.find((x) => x.id === b.dataset.id)); if (this.clientWidth < 1051) $('.main').scrollIntoView({ behavior: 'smooth' }); });
    on('.cams', 'click', (x) => { const b = x.target.closest('[data-c]'); if (b) this.turnTo(b.dataset.c); }); on('.play', 'click', () => (this.run ? this.stop() : this.play())); on('.pos', 'input', () => { this.stop(); this.i = +$('.pos').value; this.show(); });
    on('.lanes', 'click', (e) => this.point(e.clientX - $('.lanes').getBoundingClientRect().left));
  }
  set narrow(v) { this.shadowRoot.querySelector('.r').classList.toggle('narrow', !!v); }
  set hass(h) { const first = !this._hass; this._hass = h; if (first && this.isConnected) this.start(); else if (this.info) this.states(); }
  // The page is dark already. Browser add-ons that make pages dark would turn its light buttons black, this mark tells them to leave it. HA's other pages do not get it
  lock(on) { let m = document.head.querySelector('meta[name=darkreader-lock]'); if (on && !m) { m = document.createElement('meta'); m.name = 'darkreader-lock'; document.head.append(m); this.mark = m; } else if (!on && this.mark) { this.mark.remove(); this.mark = null; } }
  connectedCallback() { this.lock(true); if (this._hass) this.start(); this.sized = new ResizeObserver(() => { if (this.day && this.clientWidth !== this.wide) this.draw(); }); this.sized.observe(this); }
  disconnectedCallback() { this.lock(false); this.stop(); clearInterval(this.fresh); this.sized && this.sized.disconnect(); this.photos.clear(); this.token++; }
  async start() {
    clearInterval(this.fresh); this.fresh = setInterval(() => { if (!document.hidden && this.offset === 0) this.load(true); }, 15000);
    try { this.info = await this._hass.callWS({ type: 'home_activity/info' }); } catch (e) { this.note('Home Activity is not running. Look at Settings, Devices & services'); return; }
    let key = null; try { key = await keys.saved(); } catch (e) { /* a private window keeps nothing */ }
    this.unlock(key && key.id === this.info.key ? key : null); if (!this.key && !this.skipped) this.showKey(true); this.states(); await this.load();
  }
  unlock(key) { this.stop(); this.key = key; this.photos.setKey(key); this.$('.lk').textContent = key ? 'Lock photos' : 'Unlock photos'; this.showKey(false, true); this.states(); if (this.day) this.show(); }
  showKey(open, quiet) { if (!open && !quiet) { this.skipped = true; this.keyPanel.close(); } this.$('.keybox').hidden = !open; this.$('.main').hidden = open; if (open) { this.stop(); this.keyPanel.open(this.info, !!(this._hass.user || {}).is_admin); } else if (this.day) this.draw(); }
  note(t) { this.$('.state').textContent = t; }
  states() {
    const S = this._hass.states, on = (e) => (S[e] || {}).state === 'on', E = this.info.entities, w = S[E.watching], bad = (w && w.attributes.failing) || [], home = on(this.info.home), names = this.info.cameras.filter((c) => bad.includes(c.entity)).map((c) => c.name);
    this.$('.bar').querySelectorAll('[data-s]').forEach((b) => { const e = E[b.dataset.s], x = on(e); b.classList.toggle('on', x); b.setAttribute('aria-pressed', x); b.disabled = !S[e] || S[e].state === 'unavailable'; });
    this.note([!this.info.key ? 'No key yet, no photos are taken' : !on(E.photos) ? 'Photos are off' : this.info.disk_full ? 'The disk is almost full, photos stopped' : on(E.record) ? 'All open cameras take photos now' : on(E.recording) ? 'Taking photos now' : on(E.guard) ? 'Guard is on: every movement is photographed' : home ? 'Somebody is home: photos only at the entry door' : 'Nobody is home: every movement is photographed', names.length ? 'no photo from ' + names.join(', ') : ''].filter(Boolean).join(' · '));
  }
  go(n) { const d = Math.min(0, this.offset + n); if (d === this.offset) return; this.stop(); this.offset = d; this.cur = null; this.load(); }
  async load(quiet) {
    if (!this.info) return; const token = ++this.token, a = midnight(plusDays(new Date(), this.offset)), start = a / 1000, whole = midnight(plusDays(a, 1)) / 1000, now = Date.now() / 1000;
    if (!quiet) { this.day = null; this.$('.day').textContent = this.offset ? dayName(a) : 'Today'; this.$('.next').disabled = !this.offset; this.$('.prev').disabled = this.offset <= -this.info.days; this.$('.list').innerHTML = '<p class="dim">Loading…</p>'; }
    const i = this.info, ids = [...new Set([i.home, i.door, ...i.cameras.map((c) => c.closed || c.entity), ...[...i.motion, ...i.asleep, ...i.watched].map((x) => x.entity)].filter(Boolean))], end = Math.min(whole, now);
    try {
      const [info, events, hist] = await Promise.all([this._hass.callWS({ type: 'home_activity/info' }), this._hass.callWS({ type: 'home_activity/events', start, end: whole }),
        this._hass.callWS({ type: 'history/history_during_period', start_time: a.toISOString(), end_time: new Date(end * 1000).toISOString(), entity_ids: ids, minimal_response: false, no_attributes: false, significant_changes_only: false }).catch(() => ({}))]);
      if (token !== this.token) return; this.info = info; const day = build(info, hist, events, start, end); day.end = whole; day.now = now; const same = JSON.stringify([day.list, day.cams]); if (quiet && same === this.same) return; this.same = same;
      this.day = day; if (this.cur) this.cur = day.list.find((e) => e.id === this.cur.id) || null; this.states(); this.$('.foot').textContent = `Photos are kept for ${info.days} days` + (info.cloud ? (info.cloud.waiting ? ` · ${info.cloud.waiting} ${info.cloud.waiting === 1 ? 'file waits' : 'files wait'} here for the cloud` : ' · all of them are in the cloud') : ` and take ${size(info.size)} now`); if (!this.run) this.draw(); else this.list();
    } catch (e) { if (token === this.token && !quiet) this.$('.list').innerHTML = `<p class="dim">Could not load this day: ${esc(e.message || e.code)}</p>`; }
  }
  shown() { return this.day ? this.day.list.filter(FILTER[this.filter]) : []; }
  pick(e) { if (!e) return; this.stop(); this.cur = e; this.i = 0; this.at = e.a; this.draw(); }
  list() {
    const L = this.shown(); this.$('.lh').textContent = L.length + (L.length === 1 ? ' event' : ' events');
    this.$('.list').innerHTML = L.map((e) => { const n = e.event ? e.event.photos.length : 0; return `<button type="button" class="ev${e === this.cur ? ' on' : ''}" data-id="${esc(e.id)}"><time>${hm(e.a)}</time><span>${esc(e.title)}<small>${esc(e.sub)} · ${e.running ? 'now' : long(e.b - e.a)}</small></span><em${e.kind === 'sleep' ? ' class="z"' : ''}>${e.event ? n + (n === 1 ? ' photo' : ' photos') : ''}</em></button>`; }).join('') || '<p class="dim">Nothing here on this day.</p>';
    return L;
  }
  draw() {
    if (!this.day || this.$('.main').hidden) return; this.wide = this.clientWidth; this.shadowRoot.querySelectorAll('.flt button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.f === this.filter));
    const D = this.day, some = this.shown(); if (!this.cur || !some.includes(this.cur)) { this.cur = some.find((e) => e.event && e.event.photos.length) || some[0] || null; this.i = 0; if (this.cur) this.at = this.cur.a; } this.list();
    const span = (s) => `${s.room}${s.place ? ', ' + s.place.toLowerCase() : ''} ${hm(s.a)}–${s.b >= D.end ? '24:00' : s.b >= D.now - 2 ? 'now' : hm(s.b)}`, whole = Math.min(D.end, D.now) - D.start;
    this.$('.total').innerHTML = [D.sleep.length ? 'Asleep: ' + esc(D.sleep.map(span).join(' · ')) : '', D.cams.length ? 'Cameras on: ' + esc(D.cams.map((c) => { const t = total(c.list); return c.name + ' ' + (!t ? 'never' : t >= whole - 300 ? 'all the time' : long(t)); }).join(' · ')) : ''].filter(Boolean).join('<br>');
    this.scale = draw(D, this.$('.lanes').clientWidth || 600, D.now); this.$('.lanes').innerHTML = this.scale.svg; this.show();
  }
  // The photos of one camera. Two cameras in one row would jump between two rooms
  series() {
    const e = this.cur, all = e && e.event ? e.event.photos : [], N = new Map(); for (const [, c] of all) N.set(c, (N.get(c) || 0) + 1);
    if (!N.has(this.cam)) this.cam = [...N].reduce((a, b) => (b[1] > a[1] ? b : a), ['', 0])[0];
    return { N, list: N.size > 1 ? all.filter(([, c]) => c === this.cam) : all };
  }
  camName(id) { return (this.info.cameras.find((c) => c.id === id || c.old === id) || {}).name || id; }
  // Another camera at the same moment
  turnTo(id) { const at = (this.series().list[this.i] || [0])[0]; this.stop(); this.cam = id; const L = this.series().list; this.i = L.reduce((b, p, i) => (Math.abs(p[0] - at) < Math.abs(L[b][0] - at) ? i : b), 0); this.show(); }
  async show() {
    const e = this.cur, { N, list: P } = this.series(), n = P.length, pic = this.$('.pic'); this.$('.ctl').hidden = !n || !this.key; this.i = Math.min(this.i, Math.max(0, n - 1));
    if (n) { this.$('.pos').max = n - 1; this.$('.pos').value = this.i; this.$('.cnt').textContent = `${this.i + 1} / ${n}`; this.at = P[this.i][0] / 1000; } else if (e) this.at = e.a;
    this.$('.what').textContent = e ? e.title : ''; this.$('.why').textContent = e ? `${e.sub} · ${hm(e.a)}, ${e.running ? 'now' : long(e.b - e.a)}` : ''; this.where();
    const C = this.$('.cams'), html = N.size > 1 && this.key ? [...N].map(([id, k]) => `<button type="button" data-c="${esc(id)}" aria-pressed="${id === this.cam}">${esc(this.camName(id))} <small>${k}</small></button>`).join('') : ''; C.hidden = !html; if (C.was !== html) { C.was = html; C.innerHTML = html; }
    const say = (t) => { pic.innerHTML = `<div class="none">${esc(t)}</div>`; }, turn = this.turn = (this.turn || 0) + 1;
    if (!e) return say('Nothing to show'); if (!n) return say(e.event ? 'The cameras gave no photo' : e.kind === 'motion' && !e.away ? 'No photos: somebody was home' : 'No photos'); if (!this.key) return say(`${n} photos, locked`);
    const [ms, cam] = P[this.i], name = this.camName(cam);
    try {
      const url = await this.photos.get(e.event, P[this.i]); if (turn !== this.turn) return; const old = pic.querySelector('img');
      // The next photo is made ready first and then takes the place of the old one, so nothing blinks
      if (!old || old.src !== url) { const img = new Image(); img.src = url; await img.decode().catch(() => {}); if (turn !== this.turn) return; img.alt = `${name}, ${hms(ms / 1000)}`; if (old) old.replaceWith(img); else { pic.innerHTML = '<div class="stamp"></div>'; pic.prepend(img); } }
      this.$('.stamp').textContent = `${name} · ${hms(ms / 1000)}`; this.photos.ahead(e.event, P, this.i);
    } catch (x) { if (turn === this.turn) say(x.message === 'other key' ? 'This photo was made with another key' : x.name === 'OperationError' ? 'This photo is damaged' : x.message || 'Could not load the photo'); }
  }
  where() {
    const D = this.day, t = this.at; if (!D) return; this.$('.at').textContent = t ? hm(t) : '';
    this.$('.plan').innerHTML = D.lanes.map((l) => { const on = inside(l.list, t), z = D.sleep.some((s) => s.room === l.name && t >= s.a && t <= s.b); return `<div class="${z ? 'zz' : on ? 'on' : ''}">${esc(l.name)}${z ? ' · asleep' : on ? ' · motion' : ''}</div>`; }).join('');
    this.$('.eyes').textContent = 'Cameras on: ' + (D.cams.filter((c) => inside(c.list, t)).map((c) => c.name).join(', ') || 'none'); const c = this.shadowRoot.querySelector('.cu'); if (c && this.scale && t) c.setAttribute('d', `M${this.scale.x(t).toFixed(1)} 0v${this.scale.h - 22}`);
  }
  point(p) { const s = this.scale, L = this.shown(); if (!s || p < s.l || !L.length) return; const t = s.at(p), far = (e) => Math.max(e.a - t, t - e.b, 0) + (e.event ? 0 : 180); this.pick(L.reduce((a, b) => (far(b) < far(a) ? b : a))); }
  stop() { this.run = 0; const b = this.$('.play'); b.innerHTML = PLAY; b.setAttribute('aria-label', 'Play'); }
  // Waits for every photo, so on a slow line it plays slower and skips none
  async play() {
    const size = () => this.series().list.length, me = this.run = Date.now(), b = this.$('.play'); if (!size()) return this.stop(); b.innerHTML = STOP; b.setAttribute('aria-label', 'Stop'); if (this.i >= size() - 1) this.i = 0;
    while (this.run === me && this.isConnected) { const t = Date.now(); await this.show(); await new Promise((r) => setTimeout(r, Math.max(30, 220 - (Date.now() - t)))); if (this.run !== me) return; if (this.i >= size() - 1) return this.stop(); this.i++; }
  }
}
if (!customElements.get('home-activity-page')) customElements.define('home-activity-page', HomeActivityPage);
