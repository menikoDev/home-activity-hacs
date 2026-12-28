// Several cameras at the same moment. Every tile has a video of its own, the clock is one for all.
import { Reel } from './reel.js';
import { apart, esc, hms } from './words.js';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
export const near = (list, t) => { let best = null; for (const x of list) { if (x[0] <= t || !best) best = x; else break; } return best; };
// The frame around the tiles, for recordings and for live pictures. An odd number leaves a place for words
export const frame = (names, attr) => names.map((n, i) => `<button type="button" class="wt" ${attr(i)} aria-label="${esc(n)}, make it large"><video muted playsinline hidden></video><img alt="" hidden><span class="wn"></span><span class="ws"></span></button>`).join('') + (names.length % 2 ? '<div class="wi"><b></b><p></p></div>' : '');
export class Wall {
  // names(camera), only(): no video wanted, bad: cameras whose video this browser cannot play
  constructor(box, files, hooks, bad) { this.box = box; this.files = files; this.on = hooks; this.bad = bad; this.tiles = []; this.key = null; }
  open(event, tracks) {
    const key = event.id + '|' + [...tracks.keys()].join(); this.event = event; if (key === this.key) { for (const x of this.tiles) x.T = tracks.get(x.cam); return; }
    this.close(); this.key = key; const C = [...tracks.keys()]; this.box.innerHTML = frame(C.map(this.on.names), (i) => `data-c="${esc(C[i])}"`); const B = this.box.querySelectorAll('.wt');
    this.tiles = C.map((cam, i) => ({ cam, T: tracks.get(cam), el: B[i], v: B[i].querySelector('video'), turn: 0, state: '' }));
  }
  close() { for (const x of this.tiles) { x.turn++; if (x.reel) x.reel.close(); } this.tiles = []; this.key = null; this.box.innerHTML = ''; }
  pause() { for (const x of this.tiles) x.v.pause(); }
  film(x, t) { return this.bad.has(x.cam) || this.on.only() && x.T.photos.length ? undefined : x.T.video.find((p) => t >= p[0] && t < p[0] + p[2]); }
  what(x, t) { if (this.film(x, t)) return 'film'; const p = near(x.T.photos, t); return p ? 'p' + p[0] : 'none'; }
  // The photo of a tile stays while time goes on, so its distance is told anew
  tell(x, t) { if (x.still == null) return; const n = x.el.querySelector('.wn'), s = `${this.on.names(x.cam)} · ${hms(x.still / 1000)}${apart(x.still, t)}`; if (n.textContent !== s) n.textContent = s; }
  at(t) { return Promise.all(this.tiles.map((x) => this.one(x, t))); }
  // One tile at one moment: video, else the photo taken last
  async one(x, t) {
    const turn = ++x.turn, e = this.event, mine = () => turn === x.turn, img = () => x.el.querySelector('img'), name = (kind) => { x.still = null; x.el.querySelector('.wn').textContent = `${this.on.names(x.cam)} · ${kind}`; }, say = (s) => { x.el.querySelector('.ws').textContent = s; if (s) { x.v.hidden = true; img().hidden = true; name('no picture'); } }; x.state = this.what(x, t);
    if (x.state === 'film') {
      try {
        if (!x.reel) { x.reel = new Reel(x.v, (p) => this.files.piece(e, p), () => x.T.video); x.reel.opened = x.reel.open(); } const r = x.reel; r.speed = this.speed || 1; await r.opened; if (!mine()) return; await r.seek(t); if (!mine()) return;
        say(''); x.v.hidden = false; img().hidden = true; name('video'); return;
      } catch (q) { if (!mine()) return; if (x.reel) { x.reel.close(); x.reel = null; } if (q.message === 'codec') this.bad.add(x.cam); else if (!x.T.photos.length) return say('The video does not load'); }
    }
    x.v.pause(); const p = near(x.T.photos, t); if (!p) return say('Nothing was taken here');
    try {
      const url = await this.files.photo(e, p); if (!mine()) return; const old = img(); if (old.src !== url) { const n = new Image(); n.alt = ''; n.src = url; await n.decode().catch(() => {}); if (!mine()) return; old.replaceWith(n); }
      say(''); x.v.hidden = true; img().hidden = false; x.still = p[0]; this.tell(x, t);
    } catch (q) { if (mine()) say('This photo does not load'); }
  }
  // Runs while some camera has video. The first video leads the clock and the others follow it. speed(), mine(), told(t)
  async play(t, o) {
    let last = Date.now(), held = 0, moved = last;
    while (o.mine()) {
      const now = Date.now(), dt = now - last, speed = this.speed = o.speed(); last = now; const F = this.tiles.filter((x) => this.film(x, t)); if (!F.length) break;
      for (const x of this.tiles) { if (x.reel) x.reel.speed = speed; if (this.what(x, t) !== x.state) x.busy = this.one(x, t).finally(() => { x.busy = null; }); }
      // Shortly before a hole nothing follows in the video, that is no reason to wait
      const ready = (x) => x.reel && !x.busy && !x.v.hidden && !x.v.seeking && x.v.readyState >= 3, slow = F.filter((x) => !ready(x) && this.film(x, t + Math.max(300, 150 * speed)));
      if (slow.length && held < 5000) { held += dt; for (const x of F) if (!slow.includes(x)) x.v.pause(); moved = now; await wait(60); continue; } if (!slow.length) held = 0;
      const G = F.filter(ready), lead = G[0]; let to = t + dt * speed; if (lead && !lead.v.paused) { const q = lead.reel.now; if (q > t + 1) moved = now; if (now - moved < 1500 && q >= t - 50 && q < to + 1000 * speed) to = Math.max(t, q); }
      t = to; for (const x of G) { x.v.playbackRate = speed; if (Math.abs(x.reel.now - t) > Math.max(400, 300 * speed)) x.v.currentTime = Math.max(0, (t - x.reel.base) / 1000); if (x.v.paused) x.v.play().catch(() => {}); }
      o.told(t); await wait(60);
    }
    return t;
  }
}
