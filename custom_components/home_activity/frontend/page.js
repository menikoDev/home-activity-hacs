// Home Activity: the page. Data comes from the integration and from the history of Home Assistant.
import * as keys from './keys.js';
import { Files } from './files.js';
import { GRID, Player } from './player.js';
import { FILTER, build, group, inside, join, midnight, plusDays, total } from './day.js';
import { draw, made, moment } from './lanes.js';
import { clock, dayName, esc, hm, hms, long, mb, size } from './words.js';
import { Live } from './live.js';
import { frame } from './wall.js';
import { sizes, stored } from './usage.js';
import { KeyPanel } from './keypanel.js';
import { STYLE } from './style.js';

const I = (d) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="${d}"/></svg>`;
const PLAY = I('M8 5v14l11-7z'), STOP = I('M6 5h4v14H6zM14 5h4v14h-4z'), MENU = I('M3 6h18v2H3zM3 11h18v2H3zM3 16h18v2H3z');
const BACK = I('M6 6h2v12H6zm3.5 6 8.5 6V6z'), NEXT = I('m6 18 8.5-6L6 6zM16 6v12h2V6z'), FULL = I('M5 5h6v2H7v4H5zm8 0h6v6h-2V7h-4zM5 13h2v4h4v2H5zm12 0h2v6h-6v-2h4z'), DOWN = I('M5 20h14v-2H5zM19 9h-4V3H9v6H5l7 7z'), FILM = I('M17 10.5V7a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-3.5l4 4v-11z'), DOOR = I('M19 19V5a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2v14H3v2h18v-2zm-4-6h-2v-2h2z'), KEYB = I('M20 5H4a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2zM5 8h2v2H5zm0 3h2v2H5zm11 6H8v-2h8zm0-4h-2v-2h2zm0-3h-2V8h2zm-3 3h-2v-2h2zm0-3h-2V8h2zm-3 3H8v-2h2zm0-3H8V8h2zm9 3h-2v-2h2zm0-3h-2V8h2z'), DOTS = I('M7 10l5 5 5-5z');
const SHIELD = I('M12 1 3 5v6c0 5.6 3.8 10.7 9 12 5.2-1.3 9-6.4 9-12V5zm-1.5 16L6.5 13l1.4-1.4 2.6 2.6 6-6 1.4 1.4z'), REC = I('M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14z'), CAM = I('M4 5h4l2-2h4l2 2h4a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2zm8 3a5 5 0 1 0 0 10 5 5 0 0 0 0-10z');
const EYE = I('M12 4.5C7 4.5 2.7 7.6 1 12c1.7 4.4 6 7.5 11 7.5s9.3-3.1 11-7.5c-1.7-4.4-6-7.5-11-7.5zM12 17a5 5 0 1 1 0-10 5 5 0 0 1 0 10zm0-8a3 3 0 1 0 0 6 3 3 0 0 0 0-6z'), PIP = I('M19 11h-8v6h8zm4 8V5a2 2 0 0 0-2-2H3a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h18a2 2 0 0 0 2-2zm-2 0H3V5h18z'), SHUT = I('m19 6.4-1.4-1.4L12 10.6 6.4 5 5 6.4 10.6 12 5 17.6 6.4 19l5.6-5.6 5.6 5.6 1.4-1.4-5.6-5.6z');
const LINES = I('M3 5h11v4H3zm13 0h5v4h-5zM3 10.5h5v4H3zm7 0h11v4H10zM3 16h9v4H3zm11 0h7v4h-7z');
const KEYS = [['Space', 'play or stop'], ['J K L', 'backwards, stop, forwards. J or L again is faster'], ['← →', '5 seconds. With Shift: to the next picture'], ['↑ ↓', 'newer or older recording'], ['1 2 3', 'camera'], ['0', 'all cameras together'], ['V', 'video and photos, only video, only photos'], ['W', 'watch the whole day, the camera with motion large'], ['M', 'only motion, or everything'], ['T', 'timeline: all, only video, only photos'], ['+ −', 'zoom the timeline'], ['Z', 'whole day, or this recording'], ['[ ]', 'day before, day after'], ['C', 'live picture'], ['F', 'full screen'], ['D', 'in full screen: the day under the picture'], ['H', 'these keys']];
const HTML = `<div class="r"><div class="top"><button class="menu" type="button" aria-label="Menu">${MENU}</button><h1>Home Activity</h1><button class="btn q lk" type="button"></button>
<div class="pick" role="group" aria-label="Day"><button class="prev" type="button" aria-label="Day before">‹</button><span class="day"></span><button class="next" type="button" aria-label="Day after">›</button></div>
<button type="button" class="btn q om" title="Jumps over the time without motion and hides the check photos">Only motion</button><div class="pick flt" role="group" aria-label="Show"><button type="button" data-f="all">All</button><button type="button" data-f="photo">Recordings</button><button type="button" data-f="door">Doors</button><button type="button" data-f="away">Nobody home</button></div></div>
<div class="card bar"><div class="says"><p class="state" role="status"></p><p class="live" hidden></p></div><button type="button" class="tg" data-s="photos">${CAM}<span>Allow recording</span></button><button type="button" class="tg" data-s="guard">${SHIELD}<span>Guard</span></button><button type="button" class="tg rec" data-s="record">${REC}<span>Record now</span></button><div class="eyebar" role="group" aria-label="Cameras"></div></div>
<div class="card lock keybox" hidden></div>
<div class="main"><div class="left"><div class="card now"><div><div class="pic"><video muted playsinline hidden></video><img alt="" hidden><div class="none"></div><div class="stamp"></div><div class="pill" hidden></div><div class="wl" role="group" aria-label="All cameras" hidden></div><button type="button" class="ov" aria-label="All cameras" title="All cameras (0)" hidden>${GRID}</button><button type="button" class="fp" aria-label="Full screen" title="Full screen (F)">${FULL}</button><div class="fx" hidden><button type="button" class="fd" aria-label="The day under the picture" title="The day under the picture (D)" aria-pressed="false">${LINES}</button><button type="button" class="fo" aria-label="Leave full screen" title="Leave full screen (Esc)">${SHUT}</button></div></div>
<div class="scrub" role="slider" tabindex="0" aria-label="Time in this recording" aria-valuemin="0"><div class="marks"></div><div class="head"></div></div><div class="ends"></div>
<div class="ctl"><button class="was" type="button" aria-label="Recording before">${BACK}</button><button class="play" type="button" aria-label="Play">${PLAY}</button><button class="then" type="button" aria-label="Next recording">${NEXT}</button><output class="cnt"></output><div class="pick mode" role="group" aria-label="What to show"><button type="button" data-m="auto" title="Video, and photos where there is none">Auto</button><button type="button" data-m="video" title="Only video, the rest is jumped over">Video</button><button type="button" data-m="photo" title="Only photos">Photos</button></div>
<button class="spd" type="button" aria-label="Speed">1×</button><button class="full" type="button" aria-label="Full screen">${FULL}</button><button class="hlp" type="button" aria-label="Keys">${KEYB}</button></div>
</div>
<div class="side"><div class="cams" role="group" aria-label="Camera" hidden></div><div class="about"><b class="what"></b><p class="why"></p><h2>Where, at <span class="at"></span></h2><div class="plan"></div><p class="sum eyes" style="margin:10px 0 0"></p><div class="keep"><button type="button" class="btn q" data-k="photo">${CAM}Save photo</button><button type="button" class="btn q" data-k="video">${DOWN}Save video</button><p class="told dim" role="status"></p></div></div></div></div></div>
<div class="card ls"><h2 class="lh">Events</h2><div class="gone"></div><div class="scroll list"></div></div>
<div class="card day1"><div class="dh"><h2>The day</h2><button type="button" class="btn tour">${PLAY}<span></span></button><p class="sum total"></p><div class="pick vf" role="group" aria-label="On the timeline"><button type="button" data-v="all" title="Video and photos (T)">All</button><button type="button" data-v="video" title="Only video (T)">Video</button><button type="button" data-v="photo" title="Only photos (T)">Photos</button></div><button type="button" class="btn q rm" aria-pressed="false">Rooms</button><div class="pick zm" role="group" aria-label="Zoom"><button type="button" data-z="out" aria-label="Zoom out">−</button><button type="button" data-z="all">Whole day</button><button type="button" data-z="in" aria-label="Zoom in">+</button></div></div>
<div class="lanes"></div><p class="tip" aria-hidden="true"></p><div class="key"><span><i style="--c:#ffd36b"></i>video</span><span><i class="th" style="--c:#ffd36b"></i>photos</span><span><i class="pt"></i>check photo</span><span><i style="--c:#5fd0b5"></i>camera on</span><span><i style="--c:#6ea8f5"></i>motion</span><span><i style="--c:#ff9d7a"></i>door open</span><span><i style="--c:#c9a2ff"></i>asleep</span><span><i style="--c:#46557f"></i>nobody home</span><span><i style="--c:#d5ddf5"></i>came to the cloud</span><span><i style="--c:#f08fc0"></i>waits on this disk</span></div></div></div>
<div class="air" hidden><div class="card" role="dialog" aria-label="Live picture"><div class="ah"><div class="pick at1" role="group" aria-label="Camera"></div><button type="button" class="x" aria-label="Close">${SHUT}</button></div>
<div class="tv"><video muted playsinline></video><div class="wl" role="group" aria-label="All cameras" hidden></div><div class="off"><p role="status"></p><button type="button" class="btn go"></button></div></div>
<div class="steer" hidden></div>
<div class="af"><span class="dot"></span><p class="say"></p><button type="button" class="btn q sw"></button><button type="button" class="x pip" aria-label="Small window over the others" title="Small window over the others">${PIP}</button><button type="button" class="x big" aria-label="Full screen">${FULL}</button></div></div></div><div class="help" hidden><div class="card" role="dialog" aria-label="Keys"><h2>Keys</h2><dl>${KEYS.map(([k, t]) => `<dt>${k.split(' ').map((x) => `<kbd>${x}</kbd>`).join(' ')}</dt><dd>${t}</dd>`).join('')}</dl><button type="button" class="btn">Close</button></div></div><p class="dim foot"></p></div>`;

class HomeActivityPage extends HTMLElement {
  constructor() {
    super(); this.attachShadow({ mode: 'open' }); this.shadowRoot.innerHTML = `<style>${STYLE}</style>${HTML}`;
    // Home Assistant sets hass, narrow, route and panel on this element: those names are taken
    this.offset = 0; this.filter = 'all'; this.cur = null; this.at = 0; this.key = null; this.token = 0; this.open = null;
    this.files = new Files(async (path) => { const r = await this._hass.fetchWithAuth('/api/home_activity/photo/' + path); if (!r.ok) throw Error(r.status === 404 ? 'This file is not there any more' : r.status === 502 ? 'The cloud does not answer. Try again later' : 'Home Assistant answered ' + r.status); return r.arrayBuffer(); });
    const $ = (q) => this.shadowRoot.querySelector(q), on = (q, t, f) => $(q).addEventListener(t, f); this.$ = $;
    this.player = new Player($, this.files, { names: (id) => this.names(id), moved: (t) => { this.at = t / 1000; this.where(); }, ran: (on) => { const b = $('.play'); b.innerHTML = on ? STOP : PLAY; b.setAttribute('aria-label', on ? 'Stop' : 'Play'); this.touring(); }, ended: () => this.onward(), hot: (t) => this.hot(t / 1000), busy: (e, a, b) => this.stirs(e, a / 1000, b / 1000), turned: (on) => { try { localStorage.setItem('home-activity-many', on ? '1' : ''); } catch (e) { /* a private window */ } this.spot(); } });
    this.keyPanel = new KeyPanel($('.keybox'), async (key, pub, replace) => { if (pub) this.info = await this._hass.callWS({ type: 'home_activity/set_key', public: pub, ...(replace ? { replace: true } : {}) }); await keys.save(key); this.unlock(key); }, () => this.showKey(false));
    on('.menu', 'click', () => this.dispatchEvent(new CustomEvent('hass-toggle-menu', { bubbles: true, composed: true })));
    on('.lk', 'click', async () => { if (this.key) { await keys.forget(); this.unlock(null); } else this.showKey(true); });
    on('.prev', 'click', () => this.go(-1)); on('.next', 'click', () => this.go(1));
    on('.flt', 'click', (e) => { const b = e.target.closest('[data-f]'); if (b) { this.player.stop(); this.tour = false; this.filter = b.dataset.f; this.draw(); } });
    on('.om', 'click', () => this.motion(!this.only));
    on('.bar', 'click', (e) => { const b = e.target.closest('[data-s]'); if (b && this.info) this._hass.callService('switch', 'toggle', { entity_id: this.info.entities[b.dataset.s] }).catch(() => this.note('Did not work')); });
    on('.list', 'click', (e) => { const b = e.target.closest('.ev'); if (!b) return; if (b.dataset.g) { this.open = this.open === b.dataset.g ? null : b.dataset.g; return this.list(); } this.tour = false; this.pick(this.day.list.find((x) => x.id === b.dataset.id)); if (this.clientWidth < 1051) $('.main').scrollIntoView({ behavior: 'smooth' }); });
    on('.play', 'click', () => this.toggle()); on('.was', 'click', () => this.step(1)); on('.then', 'click', () => this.step(-1)); on('.spd', 'click', () => { $('.spd').textContent = this.player.fast() + '×'; }); on('.full', 'click', () => this.full()); on('.fp', 'click', () => this.full()); on('.fo', 'click', () => this.full()); on('.fd', 'click', () => this.under(!this.low)); this.quiet($('.now'));
    on('.keep', 'click', (e) => { const b = e.target.closest('[data-k]'); if (b) this.save(b.dataset.k === 'video'); }); on('.gone', 'click', (e) => { const b = e.target.closest('[data-id]'); if (b) this.pick(this.day.list.find((x) => x.id === b.dataset.id)); });
    this.keys = (e) => this.key1(e); this.shadowRoot.addEventListener('click', (e) => { const b = e.detail > 0 && e.target.closest && e.target.closest('button'); if (b) b.blur(); });
    on('.tour', 'click', () => this.watch()); on('.rm', 'click', () => { this.rooms = !this.rooms; try { localStorage.setItem('home-activity-rooms', this.rooms ? '1' : ''); } catch (e) { /* a private window */ } this.timeline(); }); on('.zm', 'click', (e) => { const z = e.target.closest('[data-z]'); if (z) this.zoom(z.dataset.z === 'in' ? .4 : z.dataset.z === 'out' ? 2.5 : 0); });
    on('.mode', 'click', (e) => { const b = e.target.closest('[data-m]'); if (b) this.how(b.dataset.m); }); on('.hlp', 'click', () => this.help(true)); on('.help', 'click', (e) => { if (e.target === e.currentTarget || e.target.closest('button')) this.help(false); });
    try { this.player.mode = localStorage.getItem('home-activity-mode') || 'auto'; this.player.many = !!localStorage.getItem('home-activity-many'); } catch (e) { /* a private window */ }
    try { this.rooms = !!localStorage.getItem('home-activity-rooms'); } catch (e) { this.rooms = false; }
    try { this.only = localStorage.getItem('home-activity-only') !== 'no'; } catch (e) { this.only = true; } this.player.skip = this.only; $('.om').setAttribute('aria-pressed', this.only);
    try { this.kind = localStorage.getItem('home-activity-kind'); } catch (e) { /* a private window */ } this.kind = ['video', 'photo'].includes(this.kind) ? this.kind : 'all'; this.kinds(); on('.vf', 'click', (e) => { const b = e.target.closest('[data-v]'); if (b) this.filterBy(b.dataset.v); });
    document.addEventListener('fullscreenchange', this.leave = () => { if (!document.fullscreenElement) this.large(false); });
    this.hands($('.lanes')); this.asked = {}; this.said = '';
    this.air = new Live($('.tv video'), () => this._hass.connection, (t) => { this.said = t; if (this.onair) this.eyes(); });
    on('.eyebar', 'click', (e) => { const b = e.target.closest('[data-e]'), c = b && this.info.cameras[b.dataset.i]; if (b && b.dataset.e === 'all') this.watching('all'); else if (c) { if (b.dataset.e === 'live') this.watching(c); else this.power(c); } });
    // Held down it goes on turning. The camera adds quick presses up to one movement
    on('.steer', 'pointerdown', (e) => { const b = e.target.closest('[data-b]:not([data-p])'); if (!b || b.disabled || e.button > 0) return; const go = () => this.press('button', 'press', { entity_id: b.dataset.b }); this.let(); go(); this.held = setInterval(go, 450); for (const n of ['pointerup', 'pointercancel', 'blur']) window.addEventListener(n, this.loose = this.loose || (() => this.let())); }); on('.steer', 'contextmenu', (e) => e.preventDefault());
    on('.air', 'click', (e) => { if (e.target === e.currentTarget) return this.watching(null); const b = e.target.closest('button'); if (!b) return; if (b.closest('.steer')) { if (b.dataset.e === 'power') this.power(this.info.cameras[b.dataset.i]); else if (b.dataset.p !== undefined) this.press('select', 'select_option', { entity_id: b.dataset.b, option: b.dataset.p }); else if (!e.detail) this.press('button', 'press', { entity_id: b.dataset.b }); return; } if (b.dataset.i === 'all') this.watching('all'); else if (b.dataset.i) this.watching(this.info.cameras[b.dataset.i]); else if (b.matches('.sw,.go')) this.power(this.live1()); else if (b.matches('.pip')) this.float(); else if (b.matches('.big')) this.wide1(); else this.watching(null); });
  }
  set narrow(v) { this.shadowRoot.querySelector('.r').classList.toggle('narrow', !!v); }
  set hass(h) { const first = !this._hass; this._hass = h; if (first && this.isConnected) this.start(); else if (this.info) this.states(); }
  // The page is dark already. Browser add-ons that make pages dark would turn its light buttons black, this mark tells them to leave it. HA's other pages do not get it
  lock(on) { let m = document.head.querySelector('meta[name=darkreader-lock]'); if (on && !m) { m = document.createElement('meta'); m.name = 'darkreader-lock'; document.head.append(m); this.mark = m; } else if (!on && this.mark) { this.mark.remove(); this.mark = null; } }
  connectedCallback() { this.lock(true); this.tabIndex = -1; window.addEventListener('keydown', this.keys); this.focus({ preventScroll: true }); document.addEventListener('fullscreenchange', this.leave); if (this._hass) this.start(); this.sized = new ResizeObserver(() => { const w = this.$('.lanes').clientWidth; if (this.day && w && w !== this.wide) { this.$('.tip').classList.remove('on'); this.draw(); } }); this.sized.observe(this.$('.lanes')); }
  disconnectedCallback() { this.lock(false); window.removeEventListener('keydown', this.keys); this.watching(null); this.large(false); this.player.close(); document.removeEventListener('fullscreenchange', this.leave); clearInterval(this.fresh); this.sized && this.sized.disconnect(); this.files.clear(); this.token++; }
  async start() {
    clearInterval(this.fresh); this.fresh = setInterval(() => { if (!document.hidden && this.offset === 0) this.load(true); }, 15000);
    try { this.info = await this._hass.callWS({ type: 'home_activity/info' }); } catch (e) { this.note('Home Activity is not running. Look at Settings, Devices & services'); return; }
    let key = null; try { key = await keys.saved(); } catch (e) { /* a private window keeps nothing */ }
    this.unlock(key && key.id === this.info.key ? key : null); if (!this.key && !this.skipped) this.showKey(true); this.states(); await this.load();
  }
  unlock(key) { this.player.close(); this.key = key; this.files.setKey(key); this.$('.lk').textContent = key ? 'Lock' : 'Unlock'; this.showKey(false, true); this.states(); if (this.day) this.draw(); }
  showKey(open, quiet) { if (!open && !quiet) { this.skipped = true; this.keyPanel.close(); } this.$('.keybox').hidden = !open; this.$('.main').hidden = open; if (open) { this.player.stop(); this.keyPanel.open(this.info, !!(this._hass.user || {}).is_admin); } else if (this.day) this.draw(); }
  note(t) { this.$('.state').textContent = t; }
  // A camera sees: its lens is open or its power is on. Without a switch it always does
  sees(c) { const S = this._hass.states, s = (e) => (S[e] || {}).state; if (c.closed) return s(c.closed) === 'off'; return !c.switch || s(c.switch.entity) === c.switch.on; }
  async power(c) {
    if (!c || !c.switch) return; const want = !this.sees(c), k = c.entity, w = c.switch; if (this.asked[k]) return; this.asked[k] = { want }; this.eyes();
    // The camera itself says whether it worked. A lens takes some seconds
    this.asked[k].late = setTimeout(() => { delete this.asked[k]; this.note(`${c.name} did not switch ${want ? 'on' : 'off'}. Try again`); this.eyes(); }, 20000);
    try { await this._hass.callService('switch', want === (w.on === 'on') ? 'turn_on' : 'turn_off', { entity_id: w.entity }); } catch (e) { clearTimeout((this.asked[k] || {}).late); delete this.asked[k]; this.eyes(); this.note(`${c.name}: Home Assistant could not switch it`); }
  }
  let() { clearInterval(this.held); this.held = 0; for (const n of ['pointerup', 'pointercancel', 'blur']) if (this.loose) window.removeEventListener(n, this.loose); }
  press(domain, action, data) { return this._hass.callService(domain, action, data).catch(() => { this.let(); this.$('.say').textContent = 'The camera did not move'; }); }
  // Under the live picture: what each camera can do. Turning works only while it is on, the saved position is marked while the camera looks there
  steer(C) {
    const S = this._hass.states, box = this.$('.steer'), every = C.length !== 1, live = (e) => S[e] && S[e].state !== 'unavailable';
    const html = C.map((c) => {
      const m = c.moves || {}, on = this.sees(c), a = this.asked[c.entity], i = this.info.cameras.indexOf(c), sw = every && c.switch, key = (k, t, icon) => (m[k] ? `<button type="button" class="x" data-b="${esc(m[k])}" aria-label="${esc(c.name)}: ${t}" title="${t}"${on && live(m[k]) ? '' : ' disabled'}>${icon}</button>` : ''), arrow = (d) => `<svg viewBox="0 0 24 24" style="transform:rotate(${d}deg)" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M6 11l6-6 6 6"/></svg>`;
      const turn = key('left', 'Turn left', arrow(-90)) + key('up', 'Turn up', arrow(0)) + key('down', 'Turn down', arrow(180)) + key('right', 'Turn right', arrow(90)), zoom = key('out', 'Zoom out', '<span>−</span>') + key('in', 'Zoom in', '<span>+</span>'), P = m.position && live(m.position) ? S[m.position].attributes.options || [] : [];
      if (!turn && !zoom && !P.length && !sw) return ''; return `<div class="st1">${every ? `<b>${esc(c.name)}</b>` : ''}${turn ? `<span class="grp">${turn}</span>` : ''}${zoom ? `<span class="grp">${zoom}</span>` : ''}${P.map((p) => `<button type="button" class="btn q" data-b="${esc(m.position)}" data-p="${esc(p)}" aria-pressed="${S[m.position].state === p}"${on ? '' : ' disabled'}>${esc(p)}</button>`).join('')}${sw ? `<button type="button" role="switch" class="sl${a ? ' wait' : ''}" data-e="power" data-i="${i}" aria-checked="${a ? a.want : on}" aria-label="${esc(c.name)}: the camera is ${on ? 'on' : 'off'}"><i></i></button>` : ''}</div>`;
    }).join('');
    if (box.was !== html) { box.was = html; box.innerHTML = html; } box.hidden = !html;
  }
  live1() { return this.info.cameras.find((c) => c.entity === this.onair); }
  eyes() {
    const C = this.info.cameras, busy = (c) => this.asked[c.entity]; for (const c of C) { const a = busy(c); if (a && this.sees(c) === a.want) { clearTimeout(a.late); delete this.asked[c.entity]; } }
    const html = C.map((c, i) => { const on = this.sees(c), a = busy(c); return `<div class="eye${on ? ' on' : ''}"><i class="dot"></i><b>${esc(c.name)}</b>${c.switch ? `<button type="button" role="switch" class="sl${a ? ' wait' : ''}" data-e="power" data-i="${i}" aria-checked="${a ? a.want : on}" aria-label="${esc(c.name)}: the camera is ${on ? 'on' : 'off'}"><i></i></button>` : '<small>always on</small>'}<button type="button" class="lv" data-e="live" data-i="${i}" aria-label="${esc(c.name)}, live picture">${EYE}<span>Live</span></button></div>`; }).join('') + (C.length > 1 ? `<button type="button" class="lv al" data-e="all" data-i="all">${GRID}<span>All live</span></button>` : ''), box = this.$('.eyebar');
    if (box.was !== html) { const f = this.shadowRoot.activeElement, d = f && box.contains(f) ? `[data-e=${f.dataset.e}][data-i="${f.dataset.i}"]` : ''; box.was = html; box.innerHTML = html; if (d) box.querySelector(d).focus(); }
    if (!this.onair) return; const $ = this.$, c = this.live1(), every = !c, row = C.map((x, i) => `<button type="button" data-i="${i}" aria-pressed="${x === c}">${esc(x.name)}</button>`).join(''), tabs = (C.length > 1 ? `<button type="button" data-i="all" aria-pressed="${every}">All</button>` : '') + row, T = $('.at1'); if (T.was !== tabs) { T.was = tabs; T.innerHTML = tabs; }
    $('.tv .wl').hidden = !every; $('.tv').classList.toggle('all1', every); this.steer(every ? C : [c]); if (every) return this.everyone(); this.alone(); const on = this.sees(c), a = busy(c);
    if (on) this.air.open(c.live || c.entity); else this.air.stop(); $('.tv').classList.toggle('none1', !on || !!this.said); $('.off p').textContent = !on ? (a ? `${c.name} is starting…` : `${c.name} is off`) : this.said;
    $('.off .go').hidden = on || !c.switch || !!a; $('.off .go').textContent = 'Turn on'; $('.sw').hidden = !c.switch || !on; $('.sw').disabled = !!a; $('.sw').textContent = a ? 'Turning off…' : 'Turn off'; $('.air .dot').classList.toggle('on', on && !this.said); $('.say').textContent = !on ? 'Nobody can look through this camera now' : this.said ? '' : 'Live. This window records nothing'; for (const q of ['.pip', '.big']) $(q).disabled = !on || !!this.said;
  }
  // All live pictures together. A camera that is off stays off, its tile leads to its button
  everyone() {
    const C = this.info.cameras, $ = this.$, box = $('.tv .wl'), key = C.map((c) => c.entity).join(); this.air.stop(); $('.tv').classList.remove('none1');
    if (!this.airs || this.airs.key !== key) { this.alone(); box.innerHTML = frame(C.map((c) => c.name), (i) => `data-i="${i}"`); const B = [...box.querySelectorAll('.wt')]; this.airs = B.map((b) => { b.querySelector('video').hidden = false; const x = { said: '' }; x.live = new Live(b.querySelector('video'), () => this._hass.connection, (t) => { x.said = t; if (this.onair === 'all') this.eyes(); }); x.b = b; return x; }); this.airs.key = key; }
    const good = C.filter((c, i) => { const x = this.airs[i], on = this.sees(c); if (on) x.live.open(c.live || c.entity); else x.live.stop(); x.b.classList.toggle('mo', this.info.motion.some((m) => (c.rooms || []).includes(m.room) && (this._hass.states[m.entity] || {}).state === 'on')); x.b.classList.toggle('dark', !on || !!x.said); x.b.querySelector('.wn').textContent = c.name; x.b.querySelector('.ws').textContent = !on ? (this.asked[c.entity] ? 'starting…' : 'is off') : x.said; return on && !x.said; }).length;
    const w = box.querySelector('.wi'); if (w) { w.querySelector('b').textContent = `${good} of ${C.length}`; w.querySelector('p').textContent = 'live now'; }
    $('.off .go').hidden = $('.sw').hidden = $('.pip').hidden = true; $('.big').disabled = false; $('.air .dot').classList.toggle('on', good > 0); $('.say').textContent = 'Tap a camera to make it large. This window records nothing';
  }
  alone() { if (!this.airs) return; for (const x of this.airs) x.live.stop(); this.airs = null; this.$('.tv .wl').innerHTML = ''; }
  // Opening the window never wakes a camera: one that is off stays off until its button is pressed
  watching(c) {
    if (!c) { if (!this.onair) return; this.let(); this.onair = null; this.$('.air').hidden = true; this.air.stop(); this.alone(); if (document.pictureInPictureElement) document.exitPictureInPicture().catch(() => {}); if (document.fullscreenElement) document.exitFullscreen(); this.focus({ preventScroll: true }); return; }
    this.$('.tip').classList.remove('on'); if (this.huge) this.full(); const fresh = !this.onair; const to = c === 'all' ? c : c.entity; if (this.onair !== to) { this.air.stop(); this.said = ''; } this.onair = to; this.player.stop(); this.tour = false; this.$('.air').hidden = false; const v = this.$('.tv video'); this.$('.pip').hidden = !(document.pictureInPictureEnabled && v.requestPictureInPicture); this.eyes(); if (fresh) this.$('.ah .x').focus({ focusVisible: false });
  }
  async float() { const v = this.$('.tv video'); try { if (document.pictureInPictureElement) await document.exitPictureInPicture(); else await v.requestPictureInPicture(); } catch (e) { this.$('.say').textContent = 'The browser did not allow a small window'; } }
  wide1() { const b = this.$('.tv'), v = b.querySelector('video'); if (document.fullscreenElement) document.exitFullscreen(); else if (b.requestFullscreen) b.requestFullscreen().catch(() => {}); else if (v.webkitEnterFullscreen) v.webkitEnterFullscreen(); }
  states() {
    this.eyes();
    const S = this._hass.states, on = (e) => (S[e] || {}).state === 'on', E = this.info.entities, w = S[E.watching], bad = (w && w.attributes.failing) || [], home = on(this.info.home), names = this.info.cameras.filter((c) => bad.includes(c.entity)).map((c) => c.name);
    this.$('.bar').querySelectorAll('[data-s]').forEach((b) => { const e = E[b.dataset.s], x = on(e); b.classList.toggle('on', x); b.setAttribute('aria-pressed', x); b.disabled = !S[e] || S[e].state === 'unavailable'; });
    const r = S[E.recording], film = (r && r.state === 'on' && r.attributes.video) || [], live = this.$('.live');
    live.hidden = !(r && r.state === 'on'); live.classList.toggle('red', !!film.length); live.textContent = film.length ? 'Video now: ' + this.info.cameras.filter((c) => film.includes(c.entity)).map((c) => c.name).join(', ') : 'No camera records video now, photos only';
    this.note([!this.info.key ? 'No key yet, nothing is recorded' : !on(E.photos) ? 'Recording is not allowed' : this.info.disk_full ? 'The disk is almost full, recording stopped' : on(E.record) ? 'All open cameras record now' : on(E.recording) ? 'Recording now' : on(E.guard) ? 'Guard is on: every movement is recorded' : home ? 'Somebody is home: only the entry door is recorded' : 'Nobody is home: every movement is recorded', names.length ? 'no photo from ' + names.join(', ') : '', this.info.cloud && this.info.cloud.full ? 'the cloud is almost full, photos only' : ''].filter(Boolean).join(' · '));
  }
  go(n) { const d = Math.min(0, this.offset + n); if (d === this.offset) return; this.player.stop(); this.tour = false; this.view = null; this.offset = d; this.cur = null; this.load(); }
  async load(quiet) {
    if (!this.info) return; const token = ++this.token, a = midnight(plusDays(new Date(), this.offset)), start = a / 1000, whole = midnight(plusDays(a, 1)) / 1000, now = Date.now() / 1000;
    if (!quiet) { this.day = null; this.$('.day').textContent = this.offset ? dayName(a) : 'Today'; this.$('.next').disabled = !this.offset; this.$('.prev').disabled = this.offset <= -this.info.days; this.$('.list').innerHTML = '<p class="dim">Loading…</p>'; }
    const i = this.info, ids = [...new Set([i.home, i.door, ...i.cameras.map((c) => c.closed || c.power || c.entity), ...[...i.motion, ...i.asleep, ...i.watched].map((x) => x.entity)].filter(Boolean))], end = Math.min(whole, now);
    try {
      const [info, events, use, hist] = await Promise.all([this._hass.callWS({ type: 'home_activity/info' }), this._hass.callWS({ type: 'home_activity/events', start, end: whole }), this._hass.callWS({ type: 'home_activity/usage', start, end: whole }).catch(() => null),
        this._hass.callWS({ type: 'history/history_during_period', start_time: a.toISOString(), end_time: new Date(end * 1000).toISOString(), entity_ids: ids, minimal_response: false, no_attributes: false, significant_changes_only: false }).catch(() => ({}))]);
      if (token !== this.token) return; this.info = info; const day = build(info, hist, events, start, end); day.end = whole; day.now = now; day.use = use && { ...use, cloud: !!info.cloud, total: this.offset || !info.cloud ? 0 : info.cloud.sent }; const same = JSON.stringify([day.list, day.cams, use]); if (quiet && same === this.same) return; this.same = same;
      this.day = day; if (this.cur) this.cur = day.list.find((e) => e.id === this.cur.id) || null; this.states(); this.$('.foot').textContent = `Recordings are kept for ${info.days} days` + (info.cloud ? (info.cloud.waiting ? ` · ${info.cloud.waiting} ${info.cloud.waiting === 1 ? 'file waits' : 'files wait'} here for the cloud` : ' · all of them are in the cloud') + (info.cloud.sent ? `, ${size(info.cloud.sent)} of ${size(info.cloud.limit)}` : '') : ` and take ${size(info.size)} now`); this.draw(); this.link();
    } catch (e) { if (token === this.token && !quiet) this.$('.list').innerHTML = `<p class="dim">Could not load this day: ${esc(e.message || e.code)}</p>`; }
  }
  names(id) { return (this.info.cameras.find((c) => c.id === id || c.old === id) || {}).name || id; }
  // Check photos that were opened from elsewhere stay in the list while they are open
  shown() { return this.day ? this.day.list.filter(FILTER[this.filter]).filter((e) => !this.only || e.kind !== 'check' || e === this.cur) : []; }
  motion(on) { this.only = this.player.skip = on; try { localStorage.setItem('home-activity-only', on ? '' : 'no'); } catch (e) { /* a private window */ } this.$('.om').setAttribute('aria-pressed', on); if (on && this.cur && this.cur.kind === 'check') { this.player.stop(); this.cur = null; } this.draw(); }
  // What the timeline shows. A recording opened from it plays the same: only its video, only its photos, or both
  filterBy(kind) { this.kind = ['video', 'photo'].includes(kind) ? kind : 'all'; try { localStorage.setItem('home-activity-kind', this.kind); } catch (e) { /* a private window */ } this.how(this.kind === 'all' ? 'auto' : this.kind); this.kinds(); this.draw(); }
  kinds() { this.shadowRoot.querySelectorAll('.vf button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.v === this.kind)); }
  get tour() { return this.player.follow; }
  set tour(on) { this.player.follow = on; }
  seer(id) { return this.info.cameras.find((c) => this.alike(c.id, id)); }
  // The cameras with motion in a room they watch, and since when
  hot(t) { const m = new Map(); for (const id of this.player.tracks().keys()) for (const r of (this.seer(id) || {}).rooms || []) for (const [a, b] of this.day.moves.get(r) || []) if (t >= a - 2 && t <= b + 3) m.set(id, Math.max(a, m.get(id) || 0)); return m; }
  // When something moved in this recording, with some seconds around it. null: nothing is known, or it was made without motion
  stirs(e, a, b) {
    const D = this.day; if (!D || !D.moves || e.reason === 'record' || e.reason === 'check') return null; const C = [...this.player.tracks().keys()].map((id) => this.seer(id)), all = C.some((c) => !c || !(c.rooms || []).length);
    const L = [...[...D.moves].filter(([n]) => all || C.some((c) => c.rooms.includes(n))).flatMap(([, l]) => l.map(([x, y]) => [x - 10, y + 10])), ...D.door.map(([x, y]) => [x - 10, y + 15])].filter(([x, y]) => y > a && x < b).map(([x, y]) => [Math.max(a, x), Math.min(b, y)]).sort((x, y) => x[0] - y[0]);
    return L.length ? join([[a, a], ...L, [b, b]], 20).filter(([x, y]) => y > x).map(([x, y]) => [x * 1000, y * 1000]) : null;
  }
  pick(e, at) { if (!e) return; this.cur = e; this.at = at || e.a; if (e.event) { this.player.stop(); this.player.set(e.event, this.day.door); if (at) this.player.t = at * 1000; } this.draw(); }
  // To the recording before (1) or after (-1), over all that has no picture
  step(d) { this.tour = false; const L = this.shown().filter((e) => this.has(e)), i = L.indexOf(this.cur), n = L[i < 0 ? 0 : i + d]; if (n) this.pick(n); }
  has(e) { return !!e.event && e.event.photos.length + (e.event.video || []).length > 0; }
  toggle() { if (this.player.run) this.player.stop(); else if (this.key && this.player.event) this.player.play(); }
  // Full screen: the picture has all of it, everything else lies over it and goes away by itself. Where a browser has no full screen the page covers its window
  full() { const on = !this.huge, r = this.$('.r'); this.large(on); if (on && r.requestFullscreen) r.requestFullscreen().catch(() => {}); else if (!on && document.fullscreenElement) document.exitFullscreen(); if (on) this.focus({ preventScroll: true }); }
  large(on) {
    if (!!this.huge === on) return; const $ = this.$, n = $('.now'); this.huge = on; n.classList.toggle('all', on); $('.r').classList.toggle('huge', on); $('.fx').hidden = !on; $('.fp').hidden = on; $('.full').setAttribute('aria-label', on ? 'Leave full screen' : 'Full screen'); clearInterval(this.ticks); n.classList.remove('idle');
    let low = false; try { low = !!localStorage.getItem('home-activity-under'); } catch (e) { /* a private window */ } this.under(on && low, true); if (on) { this.moved = Date.now(); this.ticks = setInterval(() => this.rest(), 300); this.rest(); }
  }
  under(on, quiet) { this.low = on; this.$('.r').classList.toggle('low', on); this.$('.fd').setAttribute('aria-pressed', on); if (!quiet) { this.moved = Date.now(); try { localStorage.setItem('home-activity-under', on ? '1' : ''); } catch (e) { /* a private window */ } } if (this.huge) this.rest(); }
  // Three seconds without a hand: only the picture is left. Not while a finger holds the bar or the keyboard is on a button
  rest() {
    const n = this.$('.now'), f = this.shadowRoot.activeElement, used = this.player.drag || this.over || (f && n.contains(f) && f.matches('button:focus-visible,.scrub:focus-visible')); if (used) this.moved = Date.now(); n.classList.toggle('idle', Date.now() - this.moved > 3000);
    n.style.setProperty('--low', this.$('.pic').getBoundingClientRect().bottom - this.$('.scrub').getBoundingClientRect().top + 'px'); this.$('.r').style.setProperty('--day', this.low ? this.$('.day1').offsetHeight + 'px' : '0px');
  }
  quiet(n) {
    const wake = () => { this.moved = Date.now(); n.classList.remove('idle'); };
    // The first touch only brings the buttons back, it does not stop or choose anything
    n.addEventListener('pointerdown', (e) => { this.hush = this.huge && n.classList.contains('idle') && e.pointerType !== 'mouse'; wake(); if (this.hush) e.stopPropagation(); }, true); n.addEventListener('click', (e) => { if (this.hush) { this.hush = false; e.stopPropagation(); e.preventDefault(); } }, true);
    n.addEventListener('pointermove', (e) => { if (this.huge && (e.movementX || e.movementY || e.pointerType !== 'mouse')) wake(); this.over = e.pointerType === 'mouse' && !!e.target.closest('.ctl,.cams,.fx,.scrub,.ov'); }); n.addEventListener('pointerleave', () => { this.over = false; });
  }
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
  badges(e) { if (!e.event) return ''; const V = new Map(); for (const [, c, n] of e.event.video || []) V.set(c, (V.get(c) || 0) + n); const v = Math.max(0, ...V.values()) / 1000, n = e.event.photos.length; return (v ? `<span class="b1" title="Video">${FILM}${clock(v)}</span>` : '') + (n ? `<span class="b2" title="Photos">${CAM}${n}</span>` : '') + (e.event.bytes ? `<span class="b3" title="Size">${mb(e.event.bytes)}</span>` : ''); }
  // The size of a recording and what each camera has of it
  weight(e) { if (!e.event || !e.event.bytes) return ''; const L = this.day.use ? sizes(this.day.use.rows, e.id) : []; return ` · ${mb(e.event.bytes)}` + (L.length > 1 ? ` (${L.map(([c, p, v]) => `${this.names(c)} ${mb(p + v)}`).join(', ')})` : ''); }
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
    if (!this.day || this.$('.main').hidden) return; this.wide = this.$('.lanes').clientWidth; this.shadowRoot.querySelectorAll('.flt button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.f === this.filter));
    const D = this.day, some = this.shown(); if (!this.cur || !some.includes(this.cur)) { this.cur = some.find((e) => this.has(e)) || some[0] || null; if (this.cur) this.at = this.cur.a; } this.list();
    const span = (s) => `${s.room}${s.place ? ', ' + s.place.toLowerCase() : ''} ${hm(s.a)}–${s.b >= D.end ? '24:00' : s.b >= D.now - 2 ? 'now' : hm(s.b)}`, away = total(D.away);
    this.$('.total').textContent = [D.door.length ? `Door opened ${D.door.length}×` : '', away >= 60 ? 'nobody home ' + long(away) : '', D.sleep.length ? 'asleep: ' + D.sleep.map(span).join(', ') : ''].filter(Boolean).join(' · ');
    this.touring(); this.timeline(); this.show();
  }
  timeline() {
    const D = this.day; if (!D || this.$('.main').hidden) return; const box = this.$('.lanes'), known = new Set(D.cams.map((c) => c.id)), E = this.shown().filter((e) => e.event && this.has(e)), K = this.kind;
    const old = [...new Set(E.flatMap((e) => [...e.event.photos, ...(e.event.video || [])].map((p) => p[1])))].filter((id) => !known.has(id) && !this.info.cameras.some((c) => c.old === id)), was = (id) => (this.info.cameras.find((c) => c.id === id) || {}).old;
    const T = [...D.cams, ...old.map((id) => ({ id, name: id, list: [] }))].map((c) => { const ids = [c.id, was(c.id)].filter(Boolean), M = E.filter((e) => e.kind !== 'check').map((e) => made(e, ids, K)), all = (k) => M.flatMap((m) => m[k]);
      return { ...c, runs: { video: all('video'), photo: all('photo') }, checks: K === 'video' ? [] : E.filter((e) => e.kind === 'check').flatMap((e) => e.event.photos.filter((p) => ids.includes(p[1])).map((p) => ({ e, t: p[0] / 1000 }))) }; }), s = this.scale = draw(D, this.view || [D.start, D.end], box.clientWidth || 600, T, this.rooms, D.now, D.use);
    const R = this.$('.rm'); R.setAttribute('aria-pressed', this.rooms); R.textContent = s.own ? 'Other rooms' : 'Rooms'; R.hidden = !s.more; this.$('[data-z=all]').disabled = this.$('[data-z=out]').disabled = !this.view;
    if (box.was !== s.html) { const keep = new Map([...box.querySelectorAll('.clip span')].filter((n) => n.firstChild).map((n) => [n.dataset.p, n.firstChild])); box.was = s.html; box.innerHTML = s.html; this.frames(keep); }
    this.spot();
  }
  // Pictures on the clips. Only what is in view is loaded
  frames(keep) {
    if (!this.key) return; const s = this.scale; this.shadowRoot.querySelectorAll('.clip').forEach((b) => {
      const c = s.tracks[b.dataset.t], g = c.clips[b.dataset.g], N = b.querySelectorAll('span'), was = (this.info.cameras.find((x) => x.id === c.id) || {}).old;
      N.forEach((n, i) => { const e = g.kind === 'photo' ? g.runs[0].e : N.length > 1 && g.events.length === 1 ? g.events[0] : g.cover, P = e.event.photos.filter((p) => p[1] === c.id || p[1] === was); if (!P.length) { n.innerHTML = FILM; return; }
        const t = g.t ? g.t * 1000 : s.at(g.left + g.width * (i + .5) / N.length) * 1000, p = g.t || N.length > 1 ? P.reduce((x, y) => (Math.abs(y[0] - t) < Math.abs(x[0] - t) ? y : x)) : P[Math.min(P.length - 1, 1)], id = n.dataset.p = e.id + '|' + p; const k = keep && keep.get(id); if (k) { keep.delete(id); n.append(k); return; }
        this.files.photo(e.event, p).then((u) => { if (n.isConnected && !n.firstChild) { const m = new Image(); m.alt = ''; m.draggable = false; m.src = u; n.append(m); } }, () => {}); }); });
  }
  // The playhead, and which clip is open
  spot() {
    const s = this.scale, t = this.at, b = this.$('.ph'); if (!s || !b) return; const [v, w] = s.view, on = !!t && t >= v && t <= w; b.hidden = !on; if (on) { b.style.transform = `translateX(${s.x(t).toFixed(1)}px)`; b.firstChild.textContent = w - v < 7200 ? hms(t) : hm(t); b.classList.toggle('lf', s.x(t) > s.W - 70); } const o = this.$('.po'); o.hidden = !t; o.style.transform = `translateX(${s.X(t).toFixed(1)}px)`;
    this.shadowRoot.querySelectorAll('.clip').forEach((n) => { const c = s.tracks[n.dataset.t]; n.classList.toggle('on', c.clips[n.dataset.g].events.includes(this.cur)); }); this.shadowRoot.querySelectorAll('.tn').forEach((n) => n.setAttribute('aria-pressed', !!this.player.event && !this.player.wall && this.alike(n.dataset.c, this.player.cam)));
  }
  alike(a, b) { return a === b || this.info.cameras.some((c) => c.id === a && c.old === b); }
  look(a, b) { const D = this.day, most = D.end - D.start, n = Math.max(120, Math.min(most, b - a)), s = Math.max(D.start, Math.min(D.end - n, (a + b) / 2 - n / 2)); this.view = n >= most - 1 ? null : [s, s + n]; this.timeline(); }
  zoom(k, at) { const D = this.day; if (!D) return; if (!k) { this.view = null; return this.timeline(); } const [a, b] = this.view || [D.start, D.end], t = at || (this.at >= a && this.at <= b ? this.at : (a + b) / 2), n = (b - a) * k, q = (t - a) / (b - a); this.look(t - n * q, t + n * (1 - q)); }
  // Mouse and finger on the timeline
  hands(box) {
    let drag = null; const tip = this.$('.tip'), at = (e) => { const r = box.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    box.addEventListener('pointerdown', (e) => { if (!this.scale || e.button > 0) return; const [x, y] = at(e), n = e.target.closest('button'); drag = { x, y, n, over: y < this.scale.over + 4, far: 0 }; if (n) return; try { box.setPointerCapture(e.pointerId); } catch (z) { /* it was lifted already */ } this.player.stop(); this.tour = false; this.slide(drag, x); });
    box.addEventListener('pointermove', (e) => { const s = this.scale; if (!s) return; const [x, y] = at(e); if (drag && !drag.n) { drag.far = Math.max(drag.far, Math.abs(x - drag.x)); return this.slide(drag, x); } if (e.pointerType !== 'mouse' || x < s.l || !this.day) { tip.classList.remove('on'); return; } const t = y < s.over + 4 ? s.day(x) : s.at(x); tip.textContent = s.store && y >= s.store[0] && y < s.store[1] ? t > this.day.now ? 'Not yet' : stored(this.day.use, t, this.day.start, (id) => this.names(id)) : `${hm(t)} · ${moment(this.day, t)}`; tip.classList.add('on'); tip.style.left = Math.max(8, Math.min(box.clientWidth - tip.offsetWidth, x + box.offsetLeft - tip.offsetWidth / 2)) + 'px'; tip.style.top = box.offsetTop - 30 + 'px'; });
    box.addEventListener('pointerleave', () => tip.classList.remove('on')); box.addEventListener('pointercancel', () => { drag = null; });
    box.addEventListener('pointerup', (e) => { const d = drag; drag = null; if (d && !d.n && d.x >= this.scale.l && !(d.over && this.view)) this.point(at(e)[0], d.over); });
    box.addEventListener('click', (e) => { const n = e.target.closest('button'), s = this.scale; if (!n || !s) return; if (n.classList.contains('tn')) return this.camera(n.dataset.c); const c = s.tracks[n.dataset.t]; this.player.stop(); this.tour = false; if (n.classList.contains('ck')) { const p = c.dots[n.dataset.n]; this.pick(p.e, p.t); if (!this.player.wall) this.camera(c.id); return; } const g = c.clips[n.dataset.g], E = g.events;
      if (E.length > 1) { const { from: a, b } = g, p = Math.max(60, (b - a) * .12), v = this.view || [this.day.start, this.day.end]; if (v[1] - v[0] > (b - a + 2 * p) * 1.3) return this.look(a - p, b + p); }
      if (g.t) { this.pick(g.runs[0].e, g.t); if (!this.player.wall) this.camera(c.id); return this.player.play(); } const f = E.length > 1 ? g.cover : E[0], t = e.detail && g.width > 100 ? s.at(at(e)[0]) : 0; this.pick(f, t > g.from && t < g.b ? t : g.from > f.a + 2 ? g.from : 0); if (!this.player.wall) this.camera(c.id); this.player.play(); });
    box.addEventListener('wheel', (e) => { if (!this.scale || !this.day) return; const [x] = at(e); if (e.ctrlKey || e.metaKey) { e.preventDefault(); this.zoom(Math.exp(e.deltaY * .01), this.scale.at(x)); } else if (this.view && Math.abs(e.deltaX) > Math.abs(e.deltaY)) { e.preventDefault(); const [a, b] = this.view, d = e.deltaX / this.scale.W * (b - a); this.look(a + d, b + d); } }, { passive: false });
  }
  // The playhead under the finger: the picture follows where there is one. On the small day the part that is shown moves
  slide(d, x) {
    const s = this.scale; if (d.over && this.view) { const t = s.day(x), n = (this.view[1] - this.view[0]) / 2; return this.look(t - n, t + n); } const t = d.over ? s.day(x) : s.at(x); if (x < s.l) return; this.at = t;
    const e = this.cur && this.cur.event && t >= this.cur.from && t <= this.cur.b ? this.cur : this.shown().find((y) => y.kind === 'photo' && this.has(y) && t >= y.from && t <= y.b); if (!e) { this.where(); return; }
    if (e !== this.cur) { this.cur = e; this.player.set(e.event, this.day.door); } this.want = t * 1000; if (this.busy) return; this.busy = true; (async () => { try { while (this.want) { const w = this.want; this.want = 0; await this.player.seek(w); } } finally { this.busy = false; } })();
  }
  camera(id) { const T = this.player.tracks(), c = [...T.keys()].find((k) => this.alike(id, k)); if (c && (c !== this.player.cam || this.player.wall)) this.player.use(c); this.spot(); }
  // All recordings of the day, one after the other
  films() { return this.shown().filter((e) => e.kind === 'photo' && this.has(e) && (this.kind !== 'video' || (e.event.video || []).length) && (this.kind !== 'photo' || e.event.photos.length)).reverse(); }
  watch() { const L = this.films(); if (this.tour) { this.tour = false; this.player.stop(); return this.touring(); } if (!L.length || !this.key) return; this.player.stop(); this.tour = true; this.pick(L[0]); this.player.play(); }
  onward() { if (!this.tour) return this.touring(); const L = this.films(), n = L[L.indexOf(this.cur) + 1]; if (!n) { this.tour = false; return this.touring(); } this.pick(n); this.player.play(); }
  touring() { const L = this.day ? this.films() : [], b = this.$('.tour'), i = L.indexOf(this.cur); b.hidden = !L.length || !this.key; b.classList.toggle('on', !!this.tour); b.innerHTML = `${this.tour ? STOP : PLAY}<span>${this.tour ? `${i + 1} of ${L.length}` : `Watch the day · ${L.length}`}</span>`; }
  how(m) { try { localStorage.setItem('home-activity-mode', m); } catch (e) { /* a private window */ } this.player.view(m); }
  pace(n) { this.player.pace(n); this.$('.spd').textContent = n + '×'; }
  help(on) { this.$('.help').hidden = !on; if (on) this.$('.help button').focus(); else this.focus({ preventScroll: true }); }
  key1(e) {
    const f = e.composedPath()[0], P = this.player; if (e.metaKey || e.ctrlKey || e.altKey || e.defaultPrevented) return;
    if (this.onair) { const c = /^[1-9]$/.test(e.key) && this.info.cameras[e.key - 1], x = e.key.toLowerCase(); if (c) this.watching(c); else if (x === '0' && this.info.cameras.length > 1) this.watching('all'); else if (x === 'escape' || x === 'c') this.watching(null); else if (x === 'f') this.wide1(); else return; e.preventDefault(); return; }
    if ( !this.key || !this.day || this.$('.main').hidden || /^(INPUT|TEXTAREA|SELECT)$/.test(f.tagName) || f.isContentEditable) return;
    // Another part of Home Assistant, a dialog for example, has its own keys
    if (f !== document.body && f !== document.documentElement && !e.composedPath().includes(this)) return; const k = e.key.length === 1 ? e.key.toLowerCase() : e.key, some = !!P.event, tab = f.tagName === 'BUTTON' && f.matches(':focus-visible'); if (this.huge) { this.moved = Date.now(); this.$('.now').classList.remove('idle'); }
    if (!this.$('.help').hidden) { if (k === 'Escape' || k === 'h') { this.help(false); e.preventDefault(); } return; } if ((k === ' ' || k === 'Enter') && tab) return;
    if (k === 'h') this.help(true); else if (k === 'c') this.watching(this.info.cameras.find((c) => this.alike(c.id, P.cam)) || this.info.cameras[0]); else if (k === 'w') this.watch(); else if (k === 'm') this.motion(!this.only); else if (k === 't') this.filterBy({ all: 'video', video: 'photo', photo: 'all' }[this.kind]); else if (k === '[' || k === ']') this.go(k === '[' ? -1 : 1); else if (k === '+' || k === '=') this.zoom(.4); else if (k === '-') this.zoom(2.5); else if (k === 'z') { if (this.view || !this.cur) this.zoom(0); else { const c = this.cur, p = Math.max(30, (c.b - c.a) * .15); this.look((c.from || c.a) - p, c.b + p); } }
    else if (k === 'ArrowUp' || k === 'ArrowDown') this.step(k === 'ArrowUp' ? -1 : 1); else if (k === 'Escape' && this.huge) this.full(); else if (k === 'd' && this.huge) this.under(!this.low); else if (k === 'Escape' && P.big) P.all(true); else if (!some) return;
    else if (k === ' ') this.toggle(); else if (k === 'k') P.stop(); else if (k === 'l') { const on = P.run && this.way !== 'j'; if (on) this.pace(Math.min(8, P.speed * 2)); else { P.stop(); this.pace(1); P.play(); } this.way = 'l'; } else if (k === 'j') { const on = P.run && this.way === 'j'; if (on) this.pace(Math.min(8, P.speed * 2)); else { P.stop(); this.pace(1); P.back(); } this.way = 'j'; }
    else if (k === 'ArrowLeft' || k === 'ArrowRight') { const d = k === 'ArrowLeft' ? -1 : 1; P.stop(); P.seek(e.shiftKey ? P.beside(d) : P.t + d * 5000); } else if (k === 'Home' || k === 'End') { P.stop(); P.seek(P.range()[k === 'Home' ? 0 : 1]); } else if (/^[1-9]$/.test(k)) { const c = this.scale.tracks[k - 1]; if (c) this.camera(c.id); } else if (k === '0') { if (P.tracks().size > 1) P.all(!P.wall); } else if (k === 'f') this.full(); else if (k === 'v' && !this.$('.mode').hidden) this.how({ auto: 'video', video: 'photo', photo: 'auto' }[P.way]); else return;
    e.preventDefault();
  }
  // The recording that is open. While it plays, a fresh list only makes the bar longer
  show() {
    const e = this.cur, some = !!e && this.has(e), P = this.player, L = this.shown().filter((x) => this.has(x)), i = L.indexOf(e); this.$('.what').textContent = e ? e.title : ''; this.$('.why').textContent = e ? `${e.sub} · ${hm(e.a)}, ${e.running ? 'now' : long(e.b - e.a)}${this.weight(e)}` : '';
    for (const q of ['.ctl', '.scrub', '.ends', '.keep']) this.$(q).hidden = !some || !this.key; this.$('.was').disabled = i < 0 || i >= L.length - 1; this.$('.then').disabled = i <= 0;
    if (!some || !this.key) { P.close(); this.$('.cams').hidden = true; P.say(!e ? 'Nothing to show' : some ? 'Locked. Your key opens it' : e.event ? 'The cameras gave no picture' : e.kind === 'motion' && !e.away ? 'Not recorded: somebody was home' : 'Not recorded'); this.where(); return; }
    this.$('[data-k=video]').hidden = !P.track.video.length; P.set(e.event, this.day.door); this.$('[data-k=video]').hidden = !P.track.video.length; if (!P.run) return P.show();
  }
  where() {
    const D = this.day, t = this.at; if (!D) return; this.$('.at').textContent = t ? hm(t) : '';
    this.$('.plan').innerHTML = D.lanes.map((l) => { const on = inside(l.list, t), z = D.sleep.some((s) => s.room === l.name && t >= s.a && t <= s.b); return `<div class="${z ? 'zz' : on ? 'on' : ''}">${esc(l.name)}${z ? ' · asleep' : on ? ' · motion' : ''}</div>`; }).join('');
    // Yellow like the rooms: a camera while something moves in a room it watches
    const hot = new Set(D.cams.filter((c) => c.id && t && c.rooms.some((n) => D.lanes.some((l) => l.name === n && inside(l.list, t)))).map((c) => c.id)), warm = (id) => [...hot].some((h) => this.alike(h, id)); this.shadowRoot.querySelectorAll('.cams [data-c],.pic .wt').forEach((b) => b.classList.toggle('mo', warm(b.dataset.c))); this.$('.pic').classList.toggle('mo', !!this.player.event && !this.player.wall && warm(this.player.cam));
    const W = this.$('.pic .wi'); if (W && t) { const m = moment(D, t); W.firstChild.textContent = hms(t); if (W.lastChild.textContent !== m) W.lastChild.textContent = m; }
    this.$('.eyes').textContent = 'Cameras on: ' + (D.cams.filter((c) => inside(c.list, t)).map((c) => c.name).join(', ') || 'none'); if (this.player.run && this.view && t && (t < this.view[0] || t > this.view[1])) { const n = this.view[1] - this.view[0]; this.look(t - n * .1, t + n * .9); } else this.spot();
  }
  // A tap on the day opens the recording there, at this time
  point(p, over) { const s = this.scale, L = this.shown(); if (!s || p < s.l || !L.length) return; const t = over ? s.day(p) : s.at(p), far = (e) => Math.max(e.a - t, t - e.b, 0) + (e.kind === 'photo' ? 0 : e.event ? 150 : 180), e = L.reduce((a, b) => (far(b) < far(a) ? b : a)); this.pick(e, e.event && t > (e.from || e.a) && t < e.b ? t : 0); }
}
if (!customElements.get('home-activity-page')) customElements.define('home-activity-page', HomeActivityPage);
