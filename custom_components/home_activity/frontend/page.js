// Home Activity: the page. Data comes from the integration and from the history of Home Assistant.
import * as keys from './keys.js';
import { Files } from './files.js';
import { Player } from './player.js';
import { FILTER, build, group, inside, midnight, plusDays, total } from './day.js';
import { draw } from './lanes.js';
import { clock, dayName, esc, hm, long, size } from './words.js';
import { KeyPanel } from './keypanel.js';
import { STYLE } from './style.js';

const I = (d) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="${d}"/></svg>`;
const PLAY = I('M8 5v14l11-7z'), STOP = I('M6 5h4v14H6zM14 5h4v14h-4z'), MENU = I('M3 6h18v2H3zM3 11h18v2H3zM3 16h18v2H3z');
const BACK = I('M6 6h2v12H6zm3.5 6 8.5 6V6z'), NEXT = I('m6 18 8.5-6L6 6zM16 6v12h2V6z'), FULL = I('M5 5h6v2H7v4H5zm8 0h6v6h-2V7h-4zM5 13h2v4h4v2H5zm12 0h2v6h-6v-2h4z'), DOWN = I('M5 20h14v-2H5zM19 9h-4V3H9v6H5l7 7z'), FILM = I('M17 10.5V7a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-3.5l4 4v-11z'), DOOR = I('M19 19V5a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2v14H3v2h18v-2zm-4-6h-2v-2h2z'), DOTS = I('M7 10l5 5 5-5z');
const SHIELD = I('M12 1 3 5v6c0 5.6 3.8 10.7 9 12 5.2-1.3 9-6.4 9-12V5zm-1.5 16L6.5 13l1.4-1.4 2.6 2.6 6-6 1.4 1.4z'), REC = I('M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14z'), CAM = I('M4 5h4l2-2h4l2 2h4a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2zm8 3a5 5 0 1 0 0 10 5 5 0 0 0 0-10z');
const HTML = `<div class="r"><div class="top"><button class="menu" type="button" aria-label="Menu">${MENU}</button><h1>Home Activity</h1><button class="btn q lk" type="button"></button>
<div class="pick" role="group" aria-label="Day"><button class="prev" type="button" aria-label="Day before">‹</button><span class="day"></span><button class="next" type="button" aria-label="Day after">›</button></div>
<div class="pick flt" role="group" aria-label="Show"><button type="button" data-f="all">All</button><button type="button" data-f="photo">Recordings</button><button type="button" data-f="door">Doors</button><button type="button" data-f="away">Nobody home</button></div></div>
<div class="card bar"><p class="state" role="status"></p><button type="button" class="tg" data-s="photos">${CAM}<span>Cameras</span></button><button type="button" class="tg" data-s="guard">${SHIELD}<span>Guard</span></button><button type="button" class="tg rec" data-s="record">${REC}<span>Record now</span></button></div>
<div class="card lock keybox" hidden></div>
<div class="main"><div class="left"><div class="card now"><div><div class="pic"><video muted playsinline hidden></video><img alt="" hidden><div class="none"></div><div class="stamp"></div></div>
<div class="scrub" role="slider" tabindex="0" aria-label="Time in this recording" aria-valuemin="0"><div class="marks"></div><div class="head"></div></div><div class="ends"></div>
<div class="ctl"><button class="was" type="button" aria-label="Recording before">${BACK}</button><button class="play" type="button" aria-label="Play">${PLAY}</button><button class="then" type="button" aria-label="Next recording">${NEXT}</button><output class="cnt"></output>
<button class="spd" type="button" aria-label="Speed">1×</button><button class="full" type="button" aria-label="Full screen">${FULL}</button></div>
<div class="cams" role="group" aria-label="Camera" hidden></div></div>
<div class="about"><b class="what"></b><p class="why"></p><h2>Where, at <span class="at"></span></h2><div class="plan"></div><p class="sum eyes" style="margin:10px 0 0"></p><div class="keep"><button type="button" class="btn q" data-k="photo">${CAM}Save photo</button><button type="button" class="btn q" data-k="video">${DOWN}Save video</button><p class="told dim" role="status"></p></div></div></div>
<div class="card"><h2>The day</h2><p class="sum total"></p><div class="lanes"></div><div class="key"><span><i style="--c:#6ea8f5"></i>motion</span><span><i style="--c:#ffd36b"></i>recording</span><span><i style="--c:#ff9d7a"></i>door open</span><span><i style="--c:#c9a2ff"></i>asleep</span><span><i style="--c:#5fd0b5"></i>camera on</span><span><i style="--c:#46557f"></i>nobody home</span></div></div></div>
<div class="card"><h2 class="lh">Events</h2><div class="gone"></div><div class="scroll list"></div></div></div><p class="dim foot"></p></div>`;

class HomeActivityPage extends HTMLElement {
  constructor() {
    super(); this.attachShadow({ mode: 'open' }); this.shadowRoot.innerHTML = `<style>${STYLE}</style>${HTML}`;
    // Home Assistant sets hass, narrow, route and panel on this element: those names are taken
    this.offset = 0; this.filter = 'all'; this.cur = null; this.at = 0; this.key = null; this.token = 0; this.open = null;
    this.files = new Files(async (path) => { const r = await this._hass.fetchWithAuth('/api/home_activity/photo/' + path); if (!r.ok) throw Error(r.status === 404 ? 'This file is not there any more' : r.status === 502 ? 'The cloud does not answer. Try again later' : 'Home Assistant answered ' + r.status); return r.arrayBuffer(); });
    const $ = (q) => this.shadowRoot.querySelector(q), on = (q, t, f) => $(q).addEventListener(t, f); this.$ = $;
    this.player = new Player($, this.files, { names: (id) => (this.info.cameras.find((c) => c.id === id || c.old === id) || {}).name || id, moved: (t) => { this.at = t / 1000; this.where(); }, ran: (on) => { const b = $('.play'); b.innerHTML = on ? STOP : PLAY; b.setAttribute('aria-label', on ? 'Stop' : 'Play'); } });
    this.keyPanel = new KeyPanel($('.keybox'), async (key, pub, replace) => { if (pub) this.info = await this._hass.callWS({ type: 'home_activity/set_key', public: pub, ...(replace ? { replace: true } : {}) }); await keys.save(key); this.unlock(key); }, () => this.showKey(false));
    on('.menu', 'click', () => this.dispatchEvent(new CustomEvent('hass-toggle-menu', { bubbles: true, composed: true })));
    on('.lk', 'click', async () => { if (this.key) { await keys.forget(); this.unlock(null); } else this.showKey(true); });
    on('.prev', 'click', () => this.go(-1)); on('.next', 'click', () => this.go(1));
    on('.flt', 'click', (e) => { const b = e.target.closest('[data-f]'); if (b) { this.player.stop(); this.filter = b.dataset.f; this.draw(); } });
    on('.bar', 'click', (e) => { const b = e.target.closest('[data-s]'); if (b && this.info) this._hass.callService('switch', 'toggle', { entity_id: this.info.entities[b.dataset.s] }).catch(() => this.note('Did not work')); });
    on('.list', 'click', (e) => { const b = e.target.closest('.ev'); if (!b) return; if (b.dataset.g) { this.open = this.open === b.dataset.g ? null : b.dataset.g; return this.list(); } this.pick(this.day.list.find((x) => x.id === b.dataset.id)); if (this.clientWidth < 1051) $('.main').scrollIntoView({ behavior: 'smooth' }); });
    on('.play', 'click', () => this.toggle()); on('.was', 'click', () => this.step(1)); on('.then', 'click', () => this.step(-1)); on('.spd', 'click', () => { $('.spd').textContent = this.player.fast() + '×'; }); on('.full', 'click', () => this.full());
    on('.keep', 'click', (e) => { const b = e.target.closest('[data-k]'); if (b) this.save(b.dataset.k === 'video'); }); on('.gone', 'click', (e) => { const b = e.target.closest('[data-id]'); if (b) this.pick(this.day.list.find((x) => x.id === b.dataset.id)); });
    this.addEventListener('keydown', (e) => { const f = e.composedPath()[0]; if (!this.key || !this.player.event || /^(INPUT|TEXTAREA)$/.test(f.tagName) || e.metaKey || e.ctrlKey || e.altKey) return; const k = e.key; if (k === ' ' && f.tagName !== 'BUTTON') this.toggle(); else if (k === 'ArrowLeft' || k === 'ArrowRight') { this.player.stop(); this.player.seek(this.player.t + (k === 'ArrowLeft' ? -5000 : 5000)); } else if (k === 'ArrowUp' || k === 'ArrowDown') this.step(k === 'ArrowUp' ? -1 : 1); else if (k === 'f') this.full(); else return; e.preventDefault(); });
    document.addEventListener('fullscreenchange', this.leave = () => { if (!document.fullscreenElement) this.shadowRoot.querySelector('.now').classList.remove('all'); });
    on('.lanes', 'click', (e) => this.point(e.clientX - $('.lanes').getBoundingClientRect().left));
  }
  set narrow(v) { this.shadowRoot.querySelector('.r').classList.toggle('narrow', !!v); }
  set hass(h) { const first = !this._hass; this._hass = h; if (first && this.isConnected) this.start(); else if (this.info) this.states(); }
  // The page is dark already. Browser add-ons that make pages dark would turn its light buttons black, this mark tells them to leave it. HA's other pages do not get it
  lock(on) { let m = document.head.querySelector('meta[name=darkreader-lock]'); if (on && !m) { m = document.createElement('meta'); m.name = 'darkreader-lock'; document.head.append(m); this.mark = m; } else if (!on && this.mark) { this.mark.remove(); this.mark = null; } }
  connectedCallback() { this.lock(true); document.addEventListener('fullscreenchange', this.leave); if (this._hass) this.start(); this.sized = new ResizeObserver(() => { if (this.day && this.clientWidth !== this.wide) this.draw(); }); this.sized.observe(this); }
  disconnectedCallback() { this.lock(false); this.player.close(); document.removeEventListener('fullscreenchange', this.leave); clearInterval(this.fresh); this.sized && this.sized.disconnect(); this.files.clear(); this.token++; }
  async start() {
    clearInterval(this.fresh); this.fresh = setInterval(() => { if (!document.hidden && this.offset === 0) this.load(true); }, 15000);
    try { this.info = await this._hass.callWS({ type: 'home_activity/info' }); } catch (e) { this.note('Home Activity is not running. Look at Settings, Devices & services'); return; }
    let key = null; try { key = await keys.saved(); } catch (e) { /* a private window keeps nothing */ }
    this.unlock(key && key.id === this.info.key ? key : null); if (!this.key && !this.skipped) this.showKey(true); this.states(); await this.load();
  }
  unlock(key) { this.player.close(); this.key = key; this.files.setKey(key); this.$('.lk').textContent = key ? 'Lock' : 'Unlock'; this.showKey(false, true); this.states(); if (this.day) this.draw(); }
  showKey(open, quiet) { if (!open && !quiet) { this.skipped = true; this.keyPanel.close(); } this.$('.keybox').hidden = !open; this.$('.main').hidden = open; if (open) { this.player.stop(); this.keyPanel.open(this.info, !!(this._hass.user || {}).is_admin); } else if (this.day) this.draw(); }
  note(t) { this.$('.state').textContent = t; }
  states() {
    const S = this._hass.states, on = (e) => (S[e] || {}).state === 'on', E = this.info.entities, w = S[E.watching], bad = (w && w.attributes.failing) || [], home = on(this.info.home), names = this.info.cameras.filter((c) => bad.includes(c.entity)).map((c) => c.name);
    this.$('.bar').querySelectorAll('[data-s]').forEach((b) => { const e = E[b.dataset.s], x = on(e); b.classList.toggle('on', x); b.setAttribute('aria-pressed', x); b.disabled = !S[e] || S[e].state === 'unavailable'; });
    this.note([!this.info.key ? 'No key yet, nothing is recorded' : !on(E.photos) ? 'Cameras are off' : this.info.disk_full ? 'The disk is almost full, recording stopped' : on(E.record) ? 'All open cameras record now' : on(E.recording) ? 'Recording now' : on(E.guard) ? 'Guard is on: every movement is recorded' : home ? 'Somebody is home: only the entry door is recorded' : 'Nobody is home: every movement is recorded', names.length ? 'no photo from ' + names.join(', ') : '', this.info.cloud && this.info.cloud.full ? 'the cloud is almost full, photos only' : ''].filter(Boolean).join(' · '));
  }
  go(n) { const d = Math.min(0, this.offset + n); if (d === this.offset) return; this.player.stop(); this.offset = d; this.cur = null; this.load(); }
  async load(quiet) {
    if (!this.info) return; const token = ++this.token, a = midnight(plusDays(new Date(), this.offset)), start = a / 1000, whole = midnight(plusDays(a, 1)) / 1000, now = Date.now() / 1000;
    if (!quiet) { this.day = null; this.$('.day').textContent = this.offset ? dayName(a) : 'Today'; this.$('.next').disabled = !this.offset; this.$('.prev').disabled = this.offset <= -this.info.days; this.$('.list').innerHTML = '<p class="dim">Loading…</p>'; }
    const i = this.info, ids = [...new Set([i.home, i.door, ...i.cameras.map((c) => c.closed || c.entity), ...[...i.motion, ...i.asleep, ...i.watched].map((x) => x.entity)].filter(Boolean))], end = Math.min(whole, now);
    try {
      const [info, events, hist] = await Promise.all([this._hass.callWS({ type: 'home_activity/info' }), this._hass.callWS({ type: 'home_activity/events', start, end: whole }),
        this._hass.callWS({ type: 'history/history_during_period', start_time: a.toISOString(), end_time: new Date(end * 1000).toISOString(), entity_ids: ids, minimal_response: false, no_attributes: false, significant_changes_only: false }).catch(() => ({}))]);
      if (token !== this.token) return; this.info = info; const day = build(info, hist, events, start, end); day.end = whole; day.now = now; const same = JSON.stringify([day.list, day.cams]); if (quiet && same === this.same) return; this.same = same;
      this.day = day; if (this.cur) this.cur = day.list.find((e) => e.id === this.cur.id) || null; this.states(); this.$('.foot').textContent = `Recordings are kept for ${info.days} days` + (info.cloud ? (info.cloud.waiting ? ` · ${info.cloud.waiting} ${info.cloud.waiting === 1 ? 'file waits' : 'files wait'} here for the cloud` : ' · all of them are in the cloud') + (info.cloud.sent ? `, ${size(info.cloud.sent)} of ${size(info.cloud.limit)}` : '') : ` and take ${size(info.size)} now`); this.draw(); this.link();
    } catch (e) { if (token === this.token && !quiet) this.$('.list').innerHTML = `<p class="dim">Could not load this day: ${esc(e.message || e.code)}</p>`; }
  }
  shown() { return this.day ? this.day.list.filter(FILTER[this.filter]) : []; }
  pick(e, at) { if (!e) return; this.cur = e; this.at = at || e.a; if (e.event) { this.player.stop(); this.player.set(e.event, this.day.door); if (at) this.player.t = at * 1000; } this.draw(); }
  // To the recording before (1) or after (-1), over all that has no picture
  step(d) { const L = this.shown().filter((e) => this.has(e)), i = L.indexOf(this.cur), n = L[i < 0 ? 0 : i + d]; if (n) this.pick(n); }
  has(e) { return !!e.event && e.event.photos.length + (e.event.video || []).length > 0; }
  toggle() { if (this.player.run) this.player.stop(); else if (this.key && this.player.event) this.player.play(); }
  full() { const n = this.$('.now'), on = !n.classList.contains('all'); n.classList.toggle('all', on); if (on && n.requestFullscreen) n.requestFullscreen().catch(() => {}); else if (document.fullscreenElement) document.exitFullscreen(); }
  // An address with ?event=<id> opens this recording, ?event=last the newest. For the notices on the phone
  link() { const w = new URLSearchParams(location.search).get('event'); if (!w || this.linked === w) return; this.linked = w; const e = this.day.list.find((x) => (w === 'last' ? x.kind === 'photo' && this.has(x) : x.id === w)); if (e) return this.pick(e); const d = /^(\d{4})-(\d\d)-(\d\d)\//.exec(w), n = d && Math.round((new Date(+d[1], d[2] - 1, +d[3]) - midnight(new Date())) / 864e5); if (d && n !== this.offset && n <= 0 && n >= -this.info.days) { this.linked = null; this.go(n - this.offset); } }
  async save(movie) {
    const t = this.$('.told'), B = this.shadowRoot.querySelectorAll('.keep button'); this.player.stop(); B.forEach((b) => { b.disabled = true; }); t.textContent = 'Getting it ready…';
    try {
      const f = await this.player.save(movie); t.textContent = '';
      if (navigator.maxTouchPoints > 0 && navigator.canShare && navigator.canShare({ files: [f] })) {
        // A share needs a fresh tap when the video took long to load
        try { await navigator.share({ files: [f] }); } catch (e) { if (e.name === 'NotAllowedError') { t.innerHTML = '<button type="button" class="btn">Ready: share it</button>'; t.firstChild.onclick = () => navigator.share({ files: [f] }).then(() => { t.textContent = ''; }, () => {}); } else if (e.name !== 'AbortError') throw e; }
      } else { const a = document.createElement('a'), u = URL.createObjectURL(f); a.href = u; a.download = f.name; a.click(); setTimeout(() => URL.revokeObjectURL(u), 60000); t.textContent = 'Saved. The file is not encrypted'; }
    } catch (e) { t.textContent = 'Could not save it: ' + this.player.why(e); } B.forEach((b) => { b.disabled = false; });
  }
  badges(e) { if (!e.event) return ''; const V = new Map(); for (const [, c, n] of e.event.video || []) V.set(c, (V.get(c) || 0) + n); const v = Math.max(0, ...V.values()) / 1000, n = e.event.photos.length; return (v ? `<span class="b1" title="Video">${FILM}${clock(v)}</span>` : '') + (n ? `<span class="b2" title="Photos">${CAM}${n}</span>` : ''); }
  list() {
    const L = this.shown(), rec = L.filter((e) => e.kind === 'photo').length, box = this.$('.list'); this.$('.lh').textContent = rec + (rec === 1 ? ' recording' : ' recordings');
    const row = (e) => (e.event ? `<button type="button" class="ev rec${e === this.cur ? ' on' : ''}" data-id="${esc(e.id)}"><span class="th">${FILM}</span><span class="tx"><b><time>${hm(e.a)}</time> ${esc(e.title)}</b><small>${esc(e.sub)} · ${e.running ? 'now' : long(e.b - e.a)}</small><em>${this.badges(e)}</em></span></button>`
      : `<button type="button" class="ev${e === this.cur ? ' on' : ''}" data-id="${esc(e.id)}"><time>${hm(e.a)}</time><span>${esc(e.title)}<small>${esc(e.sub)} · ${long(e.b - e.a)}</small></span></button>`);
    const html = group(L).map((g) => { if (!g.many) return row(g); const open = this.open === g.id || g.many.includes(this.cur); return `<button type="button" class="ev many" data-g="${esc(g.id)}" aria-expanded="${open}"><time>${hm(g.a)}</time><span>${esc(g.title)}<small>${g.many.length} movements · till ${hm(g.b)}</small></span>${DOTS}</button>${open ? g.many.map(row).join('') : ''}`; }).join('') || '<p class="dim">Nothing here on this day.</p>';
    if (box.was !== html) { box.was = html; box.innerHTML = html; this.thumbs(); }
    const D = this.day, G = D ? D.away.filter(([a, b]) => b - a >= 600).reverse() : []; this.$('.gone').innerHTML = G.map(([a, b]) => { const E = D.list.filter((e) => e.kind === 'photo' && e.b >= a && e.a <= b), n = D.door.filter(([x]) => x >= a - 5 && x <= b).length, f = E.find((e) => this.has(e)) || D.list.find((e) => e.kind === 'check' && this.has(e) && e.b >= a && e.a <= b); return `<button type="button" ${f ? `data-id="${esc(f.id)}"` : 'disabled'}><b>Nobody home ${hm(a)}–${b >= D.now - 2 ? 'now' : hm(b)}</b><small>${E.length ? E.length + (E.length === 1 ? ' recording' : ' recordings') : 'nothing recorded'}${n ? ` · door opened ${n}×` : ''}</small></button>`; }).join('');
  }
  // Small pictures, loaded when they come into view
  thumbs() {
    if (this.eye) this.eye.disconnect(); if (!this.key) return; this.eye = new IntersectionObserver((L) => { for (const x of L) if (x.isIntersecting) { this.eye.unobserve(x.target); const e = this.day && this.day.list.find((y) => y.id === x.target.dataset.id), P = e && e.event.photos; if (!P || !P.length) continue; this.files.photo(e.event, P[Math.min(P.length - 1, 1)]).then((u) => { const t = x.target.querySelector('.th'); t.innerHTML = '<img alt="">'; t.firstChild.src = u; }, () => {}); } });
    this.shadowRoot.querySelectorAll('.ev.rec').forEach((b) => this.eye.observe(b));
  }
  draw() {
    if (!this.day || this.$('.main').hidden) return; this.wide = this.clientWidth; this.shadowRoot.querySelectorAll('.flt button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.f === this.filter));
    const D = this.day, some = this.shown(); if (!this.cur || !some.includes(this.cur)) { this.cur = some.find((e) => this.has(e)) || some[0] || null; if (this.cur) this.at = this.cur.a; } this.list();
    const span = (s) => `${s.room}${s.place ? ', ' + s.place.toLowerCase() : ''} ${hm(s.a)}–${s.b >= D.end ? '24:00' : s.b >= D.now - 2 ? 'now' : hm(s.b)}`, whole = Math.min(D.end, D.now) - D.start;
    this.$('.total').innerHTML = [D.sleep.length ? 'Asleep: ' + esc(D.sleep.map(span).join(' · ')) : '', D.cams.length ? 'Cameras on: ' + esc(D.cams.map((c) => { const t = total(c.list); return c.name + ' ' + (!t ? 'never' : t >= whole - 300 ? 'all the time' : long(t)); }).join(' · ')) : ''].filter(Boolean).join('<br>');
    this.scale = draw(D, this.$('.lanes').clientWidth || 600, D.now); this.$('.lanes').innerHTML = this.scale.svg; this.show();
  }
  // The recording that is open. While it plays, a fresh list only makes the bar longer
  show() {
    const e = this.cur, some = !!e && this.has(e), P = this.player, L = this.shown().filter((x) => this.has(x)), i = L.indexOf(e); this.$('.what').textContent = e ? e.title : ''; this.$('.why').textContent = e ? `${e.sub} · ${hm(e.a)}, ${e.running ? 'now' : long(e.b - e.a)}` : '';
    for (const q of ['.ctl', '.scrub', '.ends', '.keep']) this.$(q).hidden = !some || !this.key; this.$('.was').disabled = i < 0 || i >= L.length - 1; this.$('.then').disabled = i <= 0;
    if (!some || !this.key) { P.close(); this.$('.cams').hidden = true; P.say(!e ? 'Nothing to show' : some ? 'Locked. Your key opens it' : e.event ? 'The cameras gave no picture' : e.kind === 'motion' && !e.away ? 'Not recorded: somebody was home' : 'Not recorded'); this.where(); return; }
    this.$('[data-k=video]').hidden = !P.track.video.length; P.set(e.event, this.day.door); this.$('[data-k=video]').hidden = !P.track.video.length; if (!P.run) return P.show();
  }
  where() {
    const D = this.day, t = this.at; if (!D) return; this.$('.at').textContent = t ? hm(t) : '';
    this.$('.plan').innerHTML = D.lanes.map((l) => { const on = inside(l.list, t), z = D.sleep.some((s) => s.room === l.name && t >= s.a && t <= s.b); return `<div class="${z ? 'zz' : on ? 'on' : ''}">${esc(l.name)}${z ? ' · asleep' : on ? ' · motion' : ''}</div>`; }).join('');
    this.$('.eyes').textContent = 'Cameras on: ' + (D.cams.filter((c) => inside(c.list, t)).map((c) => c.name).join(', ') || 'none'); const c = this.shadowRoot.querySelector('.cu'); if (c && this.scale && t) c.setAttribute('d', `M${this.scale.x(t).toFixed(1)} 0v${this.scale.h - 22}`);
  }
  // A tap on the day opens the recording there, at this time
  point(p) { const s = this.scale, L = this.shown(); if (!s || p < s.l || !L.length) return; const t = s.at(p), far = (e) => Math.max(e.a - t, t - e.b, 0) + (e.kind === 'photo' ? 0 : e.event ? 150 : 180), e = L.reduce((a, b) => (far(b) < far(a) ? b : a)); this.pick(e, e.event && t > e.a && t < e.b ? t : 0); }
}
if (!customElements.get('home-activity-page')) customElements.define('home-activity-page', HomeActivityPage);
