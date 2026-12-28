// Shows one event on one clock: video where there is some, photos everywhere else, every camera at the same moment.
import { Reel } from './reel.js';
import { Wall, near } from './wall.js';
import { join } from './mp4.js';
import { clock, esc, hms } from './words.js';
export const GRID = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M3 5h8v6H3zm10 0h8v6h-8zM3 13h8v6H3zm10 0h8v6h-8z"/></svg>';
const SPEEDS = [1, 2, 4, 8];
export class Player {
  // names(camera), moved(milliseconds), ran(playing), ended()
  constructor($, files, hooks) {
    this.$ = $; this.files = files; this.on = hooks; this.event = null; this.cam = ''; this.t = 0; this.speed = 1; this.turn = 0; this.zoom = null; this.mode = 'auto'; this.v = $('.pic video'); this.bad = new Set(); this.many = false; this.big = false; this.wl = new Wall($('.wl'), files, { names: hooks.names, only: () => this.mode === 'photo' }, this.bad);
    const S = $('.scrub'), go = (e) => { const r = S.getBoundingClientRect(), [a, b] = this.range(); this.seek(a + Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (b - a)); };
    S.addEventListener('pointerdown', (e) => { if (!this.event) return; this.was = !!this.run; this.stop(); try { S.setPointerCapture(e.pointerId); } catch (x) { /* it was lifted already */ } this.drag = true; go(e); }); S.addEventListener('pointermove', (e) => { if (this.drag) go(e); });
    for (const n of ['pointerup', 'pointercancel']) S.addEventListener(n, () => { if (this.drag) { this.drag = false; if (this.was) this.play(); } });
    $('.cams').addEventListener('click', (e) => { const b = e.target.closest('[data-c]'); if (b && b.dataset.c === '*') this.all(!this.wall); else if (b) this.use(b.dataset.c); }); $('.wl').addEventListener('click', (e) => { const b = e.target.closest('.wt'); if (b) this.use(b.dataset.c, b); }); $('.ov').addEventListener('click', () => this.all(true)); this.magnify($('.pic'));
  }
  // --- what there is
  set(event, spans = []) { const same = this.event && event && this.event.id === event.id; this.event = event; this.spans = spans; if (!same) { this.big = false; this.stop(); this.shut(); this.cam = ''; this.zoomOut(); this.t = this.range()[0]; } this.pick(); this.bar(); }
  tracks() {
    const e = this.event, k = e && `${e.id}|${e.photos.length}|${(e.video || []).length}`; if (k === this.key) return this.all1; this.key = k; const m = this.all1 = new Map(); if (!e) return m;
    const of = (c) => m.get(c) || m.set(c, { photos: [], video: [] }).get(c); for (const x of e.photos) of(x[1]).photos.push(x); for (const x of e.video || []) of(x[1]).video.push(x); return m;
  }
  pick() { const T = this.tracks(); if (!T.has(this.cam)) this.cam = [...T].sort((a, b) => b[1].video.length - a[1].video.length || b[1].photos.length - a[1].photos.length).map((x) => x[0])[0] || ''; }
  // All cameras together, when the recording has more than one. A camera made large goes back with the next recording
  get wall() { return this.many && !this.big && this.tracks().size > 1; }
  all(on) { const play = !!this.run; this.stop(); this.shut(); this.many = on; this.big = false; this.zoomOut(); this.on.turned(on); this.bar(); return this.show().then(() => { if (play) this.play(); }); }
  get track() { if (this.wall) { if (this.sum !== this.all1) { this.sum = this.all1; const L = [...this.all1.values()], by = (k) => L.flatMap((x) => x[k]).sort((p, q) => p[0] - q[0]); this.both = { photos: by('photos'), video: by('video') }; } return this.both; } return this.tracks().get(this.cam) || { photos: [], video: [] }; }
  // auto: video, and photos where there is none. video: jumps over the rest. photo: only the pictures. What a camera does not have falls back to auto
  get way() { const T = this.track; return this.mode === 'video' && (!T.video.some((x) => !this.bad.has(x[1]))) || this.mode === 'photo' && !T.photos.length ? 'auto' : this.mode; }
  get films() { return this.way === 'photo' ? [] : this.bad.size ? this.track.video.filter((x) => !this.bad.has(x[1])) : this.track.video; }
  view(mode) { const play = !!this.run; this.stop(); this.mode = mode; this.bar(); return this.seek(this.t).then(() => { if (play) this.play(); }); }
  range() { const L = [...this.tracks().values()], a = Math.min(...L.flatMap((x) => [...x.photos.slice(0, 1), ...x.video.slice(0, 1)].map((p) => p[0]))), b = Math.max(...L.flatMap((x) => [...x.photos.slice(-1).map((p) => p[0]), ...x.video.slice(-1).map((p) => p[0] + p[2])])); return a <= b ? [a, Math.max(b, a + 1000)] : [0, 1]; }
  film(t) { return this.films.find((p) => t >= p[0] && t < p[0] + p[2]); }
  // The next moment after t at which there is something to see
  next(t) { const p = this.way === 'video' ? null : this.track.photos.find((x) => x[0] > t), v = this.films.find((x) => x[0] > t); return Math.min(p ? p[0] : Infinity, v ? v[0] : Infinity); }

  // The picture before (-1) or after (1) this moment. In a video a tenth of a second
  beside(d) { if (this.film(this.t) && (this.wall || !this.v.hidden)) return this.t + d * 100; if (d > 0) { const n = this.next(this.t); return n === Infinity ? this.t : n; } const L = this.track.photos.filter((p) => p[0] < this.t); return L.length ? L[L.length - 1][0] : this.range()[0]; }

  // --- one moment
  seek(t) { const [a, b] = this.range(); this.t = Math.max(a, Math.min(b, t)); if (this.way === 'video' && !this.film(this.t)) this.t = this.films.map((x) => (this.t < x[0] ? x[0] : x[0] + x[2] - 1)).reduce((p, q) => (Math.abs(q - this.t) < Math.abs(p - this.t) ? q : p)); return this.show(); }
  use(cam, from) { const play = !!this.run, r = from && from.getBoundingClientRect(); this.stop(); this.shut(); this.cam = cam; this.big = this.many; this.bar(); if (r) this.grow(r); return this.show().then(() => { if (play) this.play(); }); }
  // The picture grows out of its tile
  grow(r) { const p = this.$('.pic'), b = p.getBoundingClientRect(); if (!p.animate || !b.width || matchMedia('(prefers-reduced-motion: reduce)').matches) return; p.animate([{ transformOrigin: '0 0', transform: `translate(${r.left - b.left}px,${r.top - b.top}px) scale(${r.width / b.width},${r.height / b.height})` }, { transformOrigin: '0 0', transform: 'none' }], { duration: 220, easing: 'ease-out' }); }
  say(text) { this.$('.none').textContent = text; this.$('.none').hidden = !text; if (text) { this.v.hidden = true; this.$('.pic img').hidden = true; this.$('.stamp').textContent = ''; } }
  async show() {
    const turn = ++this.turn, e = this.event, img = () => this.$('.pic img'); if (!e) return; if (this.wall) this.wl.open(e, this.tracks()); this.told(); if (this.wall) { this.say(''); this.v.hidden = true; img().hidden = true; this.wl.speed = this.speed; return this.wl.at(this.t); }
    const film = this.film(this.t);
    if (film) {
      try {
        if (!this.reel) { const r = this.reel = new Reel(this.v, (x) => this.files.piece(e, x), () => this.films.length ? this.films : this.track.video); r.speed = this.speed; r.opened = r.open(); }
        const r = this.reel; await r.opened; if (turn !== this.turn || r !== this.reel) return; await r.seek(this.t); if (turn !== this.turn) return;
        this.say(''); this.v.hidden = false; img().hidden = true; this.stamp(this.t, 'video'); return;
      } catch (x) { if (turn !== this.turn) return; if (x.message === 'codec') { this.bad.add(this.cam); this.shut(); } else if (!this.track.photos.length) return this.say(this.why(x)); }
    }
    const p = near(this.track.photos, this.t); if (!p) return this.say(this.bad.has(this.cam) ? 'This browser cannot play the video of this camera. You can still save it' : 'Nothing was taken here');
    try {
      const url = await this.files.photo(e, p); if (turn !== this.turn) return; const old = img();
      // The next photo is made ready first and then takes the place of the old one, so nothing blinks
      if (old.src !== url) { const n = new Image(); n.src = url; await n.decode().catch(() => {}); if (turn !== this.turn) return; old.replaceWith(n); }
      this.say(''); this.v.hidden = true; img().hidden = false; img().alt = `${this.on.names(this.cam)}, ${hms(p[0] / 1000)}`; this.stamp(p[0], this.bad.has(this.cam) && film ? 'photo, this browser cannot play the video' : 'photo');
      const i = this.track.photos.indexOf(p); for (const x of this.track.photos.slice(i + 1, i + 4)) this.files.photo(e, x).catch(() => {});
    } catch (x) { if (turn === this.turn) this.say(this.why(x)); }
  }
  why(x) { return x.message === 'other key' ? 'This was made with another key' : x.name === 'OperationError' ? 'This file is damaged' : x.message || 'Could not load it'; }
  stamp(t, kind) { this.$('.stamp').textContent = `${this.on.names(this.cam)} · ${hms(t / 1000)} · ${kind}`; }
  shut() { this.wl.close(); if (this.reel) { this.reel.close(); this.reel = null; } }
  close() { this.stop(); this.turn++; this.shut(); this.event = null; this.key = null; this.all1 = new Map(); }

  // --- time goes on
  stop() { const was = this.run; this.run = 0; if (was) { this.v.pause(); this.wl.pause(); this.on.ran(false); } }
  done() { this.stop(); this.on.ended(); }
  fast() { return this.pace(SPEEDS[(SPEEDS.indexOf(this.speed) + 1) % SPEEDS.length]); }
  // Backwards, picture by picture
  async back() {
    if (!this.event) return; this.stop(); const me = this.run = Date.now() + Math.random(); this.on.ran(true); const mine = () => this.run === me && this.v.isConnected;
    while (mine()) { const at = Date.now(), a = this.range()[0]; if (this.t <= a) return this.stop(); this.t = Math.max(a, this.t - 500 * this.speed); await this.show(); await new Promise((r) => setTimeout(r, Math.max(30, 500 - (Date.now() - at)))); }
  }
  pace(n) { this.speed = n; this.v.playbackRate = this.speed; if (this.reel) this.reel.speed = this.speed; return this.speed; }
  async play() {
    if (!this.event) return; const me = this.run = Date.now() + Math.random(), wait = (ms) => new Promise((r) => setTimeout(r, ms)), mine = () => this.run === me && this.v.isConnected; this.on.ran(true);
    const [a, b] = this.range(); if (this.next(this.t) === Infinity && !(this.film(this.t) && this.t < b - 300)) this.t = a;
    while (mine()) {
      const at = Date.now(); await this.show(); if (!mine()) return;
      if (this.wall && this.film(this.t)) { this.t = await this.wl.play(this.t, { mine, speed: () => this.speed, told: (t) => { this.t = t; this.told(); } }); if (!mine()) return; this.wl.pause(); const n = this.next(this.t); if (n === Infinity) return this.done(); this.t = n; continue; }
      if (!this.v.hidden && this.reel) {
        this.v.playbackRate = this.speed; await this.v.play().catch(() => {}); let still = 0, last = -1;
        // The video leads. A hole in it, or its end, gives the lead back
        while (mine() && !this.v.hidden) { await wait(80); if (!mine() || !this.reel) return; const t = this.reel.now; still = t === last ? still + 80 : 0; last = t; this.t = t; if (!this.film(t + 40 * this.speed) || this.v.ended) break; /* a fast video stops a little before a hole, because nothing follows */ if (still > 300 && !this.film(t + Math.max(300, 150 * this.speed))) break; if (still > 12000) { this.stop(); return this.say('The video does not load'); } this.told(); }
        if (!mine()) return; this.v.pause(); const f = this.film(this.t), n = this.next(f ? f[0] + f[2] - 1 : this.t); if (n === Infinity) return this.done(); this.t = n; continue;
      }
      const n = this.next(this.t); await wait(Math.max(30, 450 / this.speed - (Date.now() - at))); if (!mine()) return; if (n === Infinity) return this.done(); this.t = n;
    }
  }
  told() {
    const [a, b] = this.range(), k = (this.t - a) / (b - a); this.$('.head').style.left = (k * 100).toFixed(2) + '%'; this.$('.cnt').textContent = `${clock((this.t - a) / 1000)} / ${clock((b - a) / 1000)}`;
    const s = this.$('.scrub'); s.setAttribute('aria-valuemax', Math.round((b - a) / 1000)); s.setAttribute('aria-valuenow', Math.round((this.t - a) / 1000)); s.setAttribute('aria-valuetext', hms(this.t / 1000)); this.on.moved(this.t); this.tiles();
  }
  // The bar: video, photos, and when the door was open
  bar() {
    const [a, b] = this.range(), w = (x) => ((x - a) / (b - a) * 100).toFixed(2), T = this.track, join1 = T.video.reduce((o, [m, , n]) => { const l = o[o.length - 1]; if (l && m - l[1] < 1500) l[1] = Math.max(l[1], m + n); else o.push([m, m + n]); return o; }, []), clip = (x) => Math.max(a, Math.min(b, x));
    this.$('.scrub').dataset.m = this.way; this.$('.mode').hidden = !(T.video.length && T.photos.length); this.$('.mode').querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', x.dataset.m === this.way));
    this.$('.marks').innerHTML = join1.map(([x, y]) => `<i class="mv" style="left:${w(x)}%;width:${w(a + y - x)}%"></i>`).join('') + T.photos.map((p) => `<i class="mp" style="left:${w(p[0])}%"></i>`).join('') + this.spans.map(([x, y]) => [clip(x * 1000), clip(y * 1000)]).filter(([x, y]) => y > x).map(([x, y]) => `<i class="md" style="left:${w(x)}%;width:${w(a + y - x)}%"></i>`).join('');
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
