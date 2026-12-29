// Shows one event on one clock: video where there is some, photos everywhere else, every camera at the same moment.
import { Reel } from './reel.js';
import { Wall, near } from './wall.js';
import { join } from './mp4.js';
import { apart, clock, esc, hms, long } from './words.js';
export const GRID = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M3 5h8v6H3zm10 0h8v6h-8zM3 13h8v6H3zm10 0h8v6h-8z"/></svg>';
const SPEEDS = [1, 2, 4, 8], wait = (ms) => new Promise((r) => setTimeout(r, ms));
// Photos: ten seconds in one. A longer hole is jumped over. A camera stays large for four seconds at least
const PACE = 10, HOLE = 45000, STAY = 4000;
export class Player {
  // names(camera), moved(milliseconds), ran(playing), ended(), hot(milliseconds): camera -> since when something moves there, busy(from, to): when something moved, or null
  constructor($, files, hooks) {
    this.$ = $; this.files = files; this.on = hooks; this.event = null; this.cam = ''; this.t = 0; this.speed = 1; this.turn = 0; this.zoom = null; this.mode = 'auto'; this.v = $('.pic video'); this.bad = new Set(); this.many = false; this.big = false; this.skip = true; this.busy = null; this.pinned = false; this.since = 0; this.till = 0; this.still = null; this.wl = new Wall($('.wl'), files, { names: hooks.names, only: () => this.mode === 'photo' }, this.bad);
    const S = $('.scrub'), go = (e) => { const r = S.getBoundingClientRect(), [a, b] = this.range(); this.seek(a + Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (b - a)); };
    S.addEventListener('pointerdown', (e) => { if (!this.event) return; this.was = !!this.run; this.stop(); try { S.setPointerCapture(e.pointerId); } catch (x) { /* it was lifted already */ } this.drag = true; go(e); }); S.addEventListener('pointermove', (e) => { if (this.drag) go(e); });
    for (const n of ['pointerup', 'pointercancel']) S.addEventListener(n, () => { if (this.drag) { this.drag = false; if (this.was) this.play(); } });
    $('.cams').addEventListener('click', (e) => { const b = e.target.closest('[data-c]'); if (b && b.dataset.c === '*') this.all(!this.wall); else if (b) this.use(b.dataset.c); }); $('.wl').addEventListener('click', (e) => { const b = e.target.closest('.wt'); if (b) this.use(b.dataset.c, b); }); $('.ov').addEventListener('click', () => this.all(true)); this.magnify($('.pic'));
  }
  // --- what there is
  set(event, spans = []) { const same = this.event && event && this.event.id === event.id; this.event = event; this.spans = spans; if (!same) { this.big = false; this.pinned = false; this.since = 0; this.stop(); this.shut(); this.cam = ''; this.zoomOut(); this.t = this.range()[0]; } this.pick(); this.busy = event ? this.on.busy(event, ...this.range()) : null; this.bar(); }
  tracks() {
    const e = this.event, k = e && `${e.id}|${e.photos.length}|${(e.video || []).length}`; if (k === this.key) return this.all1; this.key = k; const m = this.all1 = new Map(); if (!e) return m;
    const of = (c) => m.get(c) || m.set(c, { photos: [], video: [] }).get(c); for (const x of e.photos) of(x[1]).photos.push(x); for (const x of e.video || []) of(x[1]).video.push(x); return m;
  }
  pick() { const T = this.tracks(); if (!T.has(this.cam)) this.cam = [...T].sort((a, b) => b[1].video.length - a[1].video.length || b[1].photos.length - a[1].photos.length).map((x) => x[0])[0] || ''; }
  // All cameras together, when the recording has more than one. A camera made large goes back with the next recording
  get wall() { return this.many && !this.big && !this.follows && this.tracks().size > 1; }
  // The camera with motion leads, until one is chosen by hand. That holds for this recording
  get follows() { return !!this.lead && !this.pinned; }
  get follow() { return !!this.lead; }
  set follow(on) { if (!!on === !!this.lead) return; if (on) { this.shut(); this.pinned = false; this.since = 0; } else if (this.many && !this.pinned) this.big = true; this.lead = on; }
  all(on) { const play = !!this.run; this.pinned = true; this.stop(); this.shut(); this.many = on; this.big = false; this.zoomOut(); this.on.turned(on); this.bar(); return this.show().then(() => { if (play) this.play(); }); }
  get track() { return this.wall ? this.whole : this.tracks().get(this.cam) || { photos: [], video: [] }; }
  // What the time runs along: one camera, or all of them
  get line() { return this.wall || this.follows ? this.whole : this.track; }
  get whole() { this.tracks(); if (this.sum !== this.all1) { this.sum = this.all1; const L = [...this.all1.values()], by = (k) => L.flatMap((x) => x[k]).sort((p, q) => p[0] - q[0]); this.both = { photos: by('photos'), video: by('video') }; } return this.both; }
  // auto: video, and photos where there is none. video: jumps over the rest. photo: only the pictures. What a camera does not have falls back to auto
  get way() { const T = this.line; return this.mode === 'video' && (!T.video.some((x) => !this.bad.has(x[1]))) || this.mode === 'photo' && !T.photos.length ? 'auto' : this.mode; }
  get films() { return this.way === 'photo' ? [] : this.bad.size ? this.line.video.filter((x) => !this.bad.has(x[1])) : this.line.video; }
  view(mode) { const play = !!this.run; this.stop(); this.mode = mode; this.bar(); return this.seek(this.t).then(() => { if (play) this.play(); }); }
  range() { const L = [...this.tracks().values()], a = Math.min(...L.flatMap((x) => [...x.photos.slice(0, 1), ...x.video.slice(0, 1)].map((p) => p[0]))), b = Math.max(...L.flatMap((x) => [...x.photos.slice(-1).map((p) => p[0]), ...x.video.slice(-1).map((p) => p[0] + p[2])])); return a <= b ? [a, Math.max(b, a + 1000)] : [0, 1]; }
  film(t) { return this.films.find((p) => t >= p[0] && t < p[0] + p[2] && (this.wall || p[1] === this.cam)); }
  any(t) { return this.films.some((p) => t >= p[0] && t < p[0] + p[2]); }
  // The next moment after t at which there is something to see
  next(t) { const p = this.way === 'video' ? null : this.line.photos.find((x) => x[0] > t), v = this.films.find((x) => x[0] > t); return Math.min(p ? p[0] : Infinity, v ? v[0] : Infinity); }

  // The picture before (-1) or after (1) this moment. In a video a tenth of a second
  beside(d) { if (this.film(this.t) && (this.wall || !this.v.hidden)) return this.t + d * 100; if (d > 0) { const n = this.next(this.t); return n === Infinity ? this.t : n; } const L = this.track.photos.filter((p) => p[0] < this.t); return L.length ? L[L.length - 1][0] : this.range()[0]; }

  // --- one moment
  // The very end of a video has no picture any more, so the last one is taken a tenth of a second before
  seek(t) { const [a, b] = this.range(); this.t = Math.max(a, Math.min(b, t)); if (this.way === 'video' && !this.film(this.t)) this.t = this.films.map((x) => (this.t < x[0] ? x[0] : Math.max(x[0], x[0] + x[2] - 100))).reduce((p, q) => (Math.abs(q - this.t) < Math.abs(p - this.t) ? q : p)); return this.show(); }
  use(cam, from) { this.pinned = true; const play = !!this.run, r = from && from.getBoundingClientRect(); this.stop(); this.shut(); this.cam = cam; this.big = this.many; this.bar(); if (r) this.grow(r); return this.show().then(() => { if (play) this.play(); }); }
  // The picture grows out of its tile
  grow(r) { const p = this.$('.pic'), b = p.getBoundingClientRect(); if (!p.animate || !b.width || matchMedia('(prefers-reduced-motion: reduce)').matches) return; p.animate([{ transformOrigin: '0 0', transform: `translate(${r.left - b.left}px,${r.top - b.top}px) scale(${r.width / b.width},${r.height / b.height})` }, { transformOrigin: '0 0', transform: 'none' }], { duration: 220, easing: 'ease-out' }); }
  say(text) { this.$('.none').textContent = text; this.$('.none').hidden = !text; if (text) { this.still = null; this.v.hidden = true; this.$('.pic img').hidden = true; this.$('.stamp').textContent = ''; } }
  async show() {
    const turn = ++this.turn, e = this.event, img = () => this.$('.pic img'); if (!e) return; if (this.wall) this.wl.open(e, this.tracks()); this.told(); if (this.wall) { this.say(''); this.v.hidden = true; img().hidden = true; this.wl.speed = this.speed; return this.wl.at(this.t); }
    const film = this.film(this.t);
    if (film) {
      try {
        if (!this.reel) { const r = this.reel = new Reel(this.v, (x) => this.files.piece(e, x), () => this.track.video); r.speed = this.speed; r.opened = r.open(); }
        const r = this.reel; await r.opened; if (turn !== this.turn || r !== this.reel) return; await r.seek(this.t); if (turn !== this.turn) return;
        this.say(''); this.v.hidden = false; img().hidden = true; this.still = null; this.stamp(this.t, 'video'); return;
      } catch (x) { if (turn !== this.turn) return; if (x.message === 'codec') { this.bad.add(this.cam); this.shut(); } else if (!this.track.photos.length) return this.say(this.why(x)); }
    }
    const p = near(this.track.photos, this.t); if (!p) return this.say(this.bad.has(this.cam) ? 'This browser cannot play the video of this camera. You can still save it' : 'Nothing was taken here');
    try {
      const url = await this.files.photo(e, p); if (turn !== this.turn) return; const old = img();
      // The next photo is made ready first and then takes the place of the old one, so nothing blinks
      if (old.src !== url) { const n = new Image(); n.src = url; await n.decode().catch(() => {}); if (turn !== this.turn) return; old.replaceWith(n); }
      this.say(''); this.v.hidden = true; img().hidden = false; img().alt = `${this.on.names(this.cam)}, ${hms(p[0] / 1000)}`; this.still = [p[0], this.bad.has(this.cam) && film ? 'photo, this browser cannot play the video' : 'photo']; this.stamp(p[0], this.still[1] + apart(p[0], this.t));
      const i = this.track.photos.indexOf(p); for (const x of this.track.photos.slice(i + 1, i + 4)) this.files.photo(e, x).catch(() => {});
    } catch (x) { if (turn === this.turn) this.say(this.why(x)); }
  }
  why(x) { return x.message === 'other key' ? 'This was made with another key' : x.name === 'OperationError' ? 'This file is damaged' : x.message || 'Could not load it'; }
  stamp(t, kind) { this.$('.stamp').textContent = `${this.on.names(this.cam)} · ${hms(t / 1000)} · ${kind}`; }
  shut() { this.still = null; this.wl.close(); if (this.reel) { this.reel.close(); this.reel = null; } }
  close() { this.stop(); this.turn++; this.shut(); this.event = null; this.key = null; this.all1 = new Map(); }

  // --- time goes on
  stop() { const was = this.run; this.run = 0; this.rolling = false; this.till = 0; this.pill(); if (was) { this.v.pause(); this.wl.pause(); this.on.ran(false); } }
  done() { this.stop(); this.on.ended(); }
  fast() { return this.pace(SPEEDS[(SPEEDS.indexOf(this.speed) + 1) % SPEEDS.length]); }
  // Backwards, picture by picture
  async back() {
    if (!this.event) return; this.stop(); const me = this.run = Date.now() + Math.random(); this.on.ran(true); const mine = () => this.run === me && this.v.isConnected;
    while (mine()) { const at = Date.now(), a = this.range()[0]; if (this.t <= a) return this.stop(); this.t = Math.max(a, this.t - 500 * this.speed); await this.show(); await new Promise((r) => setTimeout(r, Math.max(30, 500 - (Date.now() - at)))); }
  }
  pace(n) { this.speed = n; this.v.playbackRate = this.speed; if (this.reel) this.reel.speed = this.speed; return this.speed; }
  async play() {
    if (!this.event) return; const me = this.run = Date.now() + Math.random(), mine = () => this.run === me && this.v.isConnected; this.on.ran(true);
    const [a, b] = this.range(); if (this.next(this.t) === Infinity && !(this.any(this.t) && this.t < b - 300)) this.t = a;
    // Who starts in a quiet part wants to see it
    this.free = this.t > a + 1000 && !!this.quiet(this.t);
    while (mine()) {
      const q = this.calm(); if (q === Infinity) return this.done();
      if (q) { this.note(`${long((q - this.t) / 1000)} without motion`); const n = this.next(q - 1); this.t = this.any(q) || n === Infinity || this.quiet(n) ? q : n; }
      await this.chase(mine); if (!mine()) return; const at = Date.now(); await this.show(); if (!mine()) return;
      if (this.wall ? this.film(this.t) : !this.v.hidden) this.rolling = false;
      if (this.wall && this.film(this.t)) {
        this.t = await this.wl.play(this.t, { mine: () => mine() && !this.calm(), speed: () => this.speed, told: (t) => { this.t = t; this.told(); } }); if (!mine()) return; this.wl.pause();
      } else if (!this.v.hidden && this.reel) {
        this.v.playbackRate = this.speed; await this.v.play().catch(() => {}); let still = 0, last = -1, away = false;
        // The video leads. A hole in it, or its end, gives the lead back
        while (mine() && !this.v.hidden) { await wait(80); if (!mine() || !this.reel) return; const t = this.reel.now; still = t === last ? still + 80 : 0; last = t; this.t = t; if (this.calm() || this.other()) { away = true; break; } if (!this.film(t + 40 * this.speed) || this.v.ended) break; /* a fast video stops a little before a hole, because nothing follows */ if (still > 300 && !this.film(t + Math.max(300, 150 * this.speed))) break; if (still > 12000) { this.stop(); return this.say('The video does not load'); } this.told(); }
        if (!mine()) return; this.v.pause(); const f = !away && this.film(this.t); if (f) this.t = f[0] + f[2];
      } else { await this.roll(at, mine); if (!mine()) return; if (this.over) return this.done(); continue; }
      if (this.calm() || this.any(this.t)) continue; const n = this.next(this.t); if (n === Infinity) return this.done(); if (this.way === 'video' || n - this.t < 1500) this.t = n;
    }
  }
  // Photos: the time runs evenly, PACE times faster than it was, up to the next thing to see
  async roll(at, mine) {
    const n = this.next(this.t); this.over = false; if (n === Infinity) { await wait(Math.max(30, 450 / this.speed - (Date.now() - at))); this.over = this.next(this.t) === Infinity; return; }
    if (this.way === 'video') { this.t = n; return; }
    if (n - this.t > HOLE) { await wait(Math.max(30, 1200 / this.speed - (Date.now() - at))); if (!mine()) return; this.note(`${long((n - this.t) / 1000)} without a picture`); this.t = n; return; }
    this.rolling = true; let last = at; while (this.t < n) { await wait(40); if (!mine()) return; const now = Date.now(); this.t = Math.min(n, this.t + (now - last) * PACE * this.speed); last = now; if (this.t < n) { this.told(); if (this.calm() || this.other()) break; } }
  }
  // The next moment with motion, 0 when there is some now, Infinity when none follows
  quiet(t) { if (!this.skip || !this.busy) return 0; for (const [a, b] of this.busy) { if (t < a) return a; if (t < b) return 0; } return Infinity; }
  calm() { const q = this.quiet(this.t); if (!q) this.free = false; return this.free ? 0 : q; }
  // While the day is watched the large picture goes to the camera where something moves. It stays while something moves there, and never for less than STAY
  other() {
    const M = this.tracks(), t = this.t; if (!this.follows || this.zoom || M.size < 2) return ''; const way = this.way, can = (c) => { const x = M.get(c); return !x ? 0 : way !== 'photo' && !this.bad.has(c) && x.video.some((p) => t >= p[0] && t < p[0] + p[2]) ? 2 : way !== 'video' && x.photos.some((p) => Math.abs(p[0] - t) < HOLE) ? 1 : 0; };
    const hot = this.on.hot(t), here = can(this.cam); if (here && (hot.has(this.cam) || Date.now() - this.since < STAY)) return ''; const L = [...M.keys()].filter((c) => c !== this.cam && can(c)), H = L.filter((c) => hot.has(c));
    return (H.length ? H.sort((p, q) => can(q) - can(p) || hot.get(q) - hot.get(p)) : here ? [] : L.sort((p, q) => can(q) - can(p)))[0] || '';
  }
  async chase(mine) {
    const c = this.other(); if (!c) return; this.v.pause(); const p = near(this.tracks().get(c).photos, this.t); let n = null;
    // Its photo is there before the video is ready, so the picture is never black
    if (p && Math.abs(p[0] - this.t) < HOLE) try { n = new Image(); n.src = await this.files.photo(this.event, p); await n.decode(); } catch (x) { n = null; } if (!mine()) return;
    this.shut(); this.cam = c; this.since = Date.now(); if (n) { this.$('.pic img').replaceWith(n); this.v.hidden = true; this.still = [p[0], 'photo']; } this.bar();
  }
  // What the time does just now, on the picture
  note(text) { this.word = text; this.till = Date.now() + 2000; this.pill(); }
  pill() { const p = this.$('.pill'), s = !this.run ? '' : Date.now() < this.till ? this.word : this.rolling ? `Photos · ${PACE * this.speed}×` : ''; if (p.textContent !== s) p.textContent = s; p.hidden = !s; }
  told() {
    const [a, b] = this.range(), k = (this.t - a) / (b - a); this.$('.head').style.left = (k * 100).toFixed(2) + '%'; this.$('.cnt').textContent = `${clock((this.t - a) / 1000)} / ${clock((b - a) / 1000)}`;
    const s = this.$('.scrub'); s.setAttribute('aria-valuemax', Math.round((b - a) / 1000)); s.setAttribute('aria-valuenow', Math.round((this.t - a) / 1000)); s.setAttribute('aria-valuetext', hms(this.t / 1000)); this.on.moved(this.t); this.tiles(); this.pill();
    // A photo stays while the time goes on, so its distance is told anew
    if (this.wall) for (const x of this.wl.tiles) this.wl.tell(x, this.t); else if (this.still) this.stamp(this.still[0], this.still[1] + apart(this.still[0], this.t));
  }
  // The bar: video, photos, and when the door was open
  bar() {
    const [a, b] = this.range(), w = (x) => ((x - a) / (b - a) * 100).toFixed(2), T = this.line, join1 = T.video.reduce((o, [m, , n]) => { const l = o[o.length - 1]; if (l && m - l[1] < 1500) l[1] = Math.max(l[1], m + n); else o.push([m, m + n]); return o; }, []), clip = (x) => Math.max(a, Math.min(b, x));
    this.$('.scrub').dataset.m = this.way; this.$('.mode').hidden = !(T.video.length && T.photos.length); this.$('.mode').querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', x.dataset.m === this.way));
    this.$('.marks').innerHTML = join1.map(([x, y]) => `<i class="mv" style="left:${w(x)}%;width:${w(a + y - x)}%"></i>`).join('') + [...new Set(T.photos.map((p) => (+w(p[0])).toFixed(1)))].map((p) => `<i class="mp" style="left:${p}%"></i>`).join('') + this.spans.map(([x, y]) => [clip(x * 1000), clip(y * 1000)]).filter(([x, y]) => y > x).map(([x, y]) => `<i class="md" style="left:${w(x)}%;width:${w(a + y - x)}%"></i>`).join('');
    this.$('.ends').innerHTML = this.event ? `<span>${hms(a / 1000)}</span><span>${hms(b / 1000)}</span>` : '';
    const C = this.$('.cams'), M = this.tracks(), W = this.wall; C.hidden = M.size < 2; this.$('.wl').hidden = !W; this.$('.ov').hidden = W || M.size < 2; this.$('.now').classList.toggle('many', W); const html = M.size < 2 ? '' : [...M].map(([c, x]) => `<button type="button" data-c="${esc(c)}" aria-pressed="${!W && c === this.cam}"><img alt="" hidden><b>${esc(this.on.names(c))}</b><small>${[x.video.length ? 'video' : '', x.photos.length ? 'photos' : ''].filter(Boolean).join(' + ')}</small></button>`).join('') + `<button type="button" class="ac" data-c="*" aria-pressed="${W}"><span>${GRID}</span><b>All cameras</b><small>the same moment</small></button>`; if (C.was !== html) { C.was = html; C.innerHTML = html; }
  }
  // The other cameras at this moment, small
  tiles() {
    const M = this.tracks(); if (M.size < 2) return; for (const b of this.$('.cams').querySelectorAll('button:not(.ac)')) { const p = near((M.get(b.dataset.c) || { photos: [] }).photos, this.t), i = b.querySelector('img'), e = this.event; if (!p || i.at === p[0]) continue; if (this.run && this.speed > 2 && Date.now() - (i.on || 0) < 700) continue; i.at = p[0]; i.on = Date.now(); this.files.photo(e, p).then((u) => { if (i.at === p[0]) { i.src = u; i.hidden = false; } }, () => {}); }
  }
  // --- look closer: two taps, then move the picture
  zoomOut() { this.zoom = null; const p = this.$('.pic'); p.classList.remove('big'); p.style.removeProperty('--z'); }
  magnify(p) {
    const put = () => p.style.setProperty('--z', `translate(${this.zoom.x}px,${this.zoom.y}px) scale(${this.zoom.k})`), lim = () => { const w = p.clientWidth, h = p.clientHeight, z = this.zoom; z.x = Math.min(0, Math.max(w - w * z.k, z.x)); z.y = Math.min(0, Math.max(h - h * z.k, z.y)); }; let from = null, tap = null;
    const big = (e) => { if (this.zoom) return this.zoomOut(); const r = p.getBoundingClientRect(), k = 3; this.zoom = { k, x: -(e.clientX - r.left) * (k - 1), y: -(e.clientY - r.top) * (k - 1) }; lim(); p.classList.add('big'); put(); };
    p.addEventListener('pointerdown', (e) => { from = { x: e.clientX, y: e.clientY, z: this.zoom && { ...this.zoom }, far: 0 }; if (this.zoom) try { p.setPointerCapture(e.pointerId); } catch (x) { /* it was lifted already */ } });
    p.addEventListener('pointermove', (e) => { if (!from) return; from.far = Math.max(from.far, Math.hypot(e.clientX - from.x, e.clientY - from.y)); if (from.z && this.zoom) { this.zoom.x = from.z.x + e.clientX - from.x; this.zoom.y = from.z.y + e.clientY - from.y; lim(); put(); } });
    p.addEventListener('pointercancel', () => { from = null; }); p.addEventListener('pointerup', (e) => { const f = from; from = null; if (!f || e.target.closest('button,.wl') || f.far > 8 || !this.event || !this.$('.none').hidden) return; if (tap) { clearTimeout(tap); tap = null; big(e); } else tap = setTimeout(() => { tap = null; if (this.run) this.stop(); else this.play(); }, 260); });
  }
  // --- take it along
  async save(movie) {
    const e = this.event, T = this.track, d = new Date(movie ? T.video[0][0] : this.t), n = (x) => String(x).padStart(2, '0'), name = `home-${d.getFullYear()}-${n(d.getMonth() + 1)}-${n(d.getDate())}-${n(d.getHours())}${n(d.getMinutes())}${n(d.getSeconds())}-${this.on.names(this.cam).toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
    let blob; if (movie) { const L = []; for (const x of T.video) L.push([x[0], await this.files.piece(e, x)]); blob = join(L); } else if (!this.v.hidden) { const c = document.createElement('canvas'); c.width = this.v.videoWidth; c.height = this.v.videoHeight; c.getContext('2d').drawImage(this.v, 0, 0); blob = await new Promise((r) => c.toBlob(r, 'image/jpeg', .92)); } else blob = await (await fetch(this.$('.pic img').src)).blob();
    return new File([blob], name + (movie ? '.mp4' : '.jpg'), { type: blob.type });
  }
}
