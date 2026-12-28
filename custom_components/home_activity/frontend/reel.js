// Plays the pieces of one camera as one video, and loads only what is needed next.
import { begins, codec, join } from './mp4.js';
const MS = () => window.ManagedMediaSource || window.MediaSource;
const until = (o, name, ms) => new Promise((ok) => { const f = () => { clearTimeout(t); o.removeEventListener(name, f); ok(); }, t = setTimeout(f, ms); o.addEventListener(name, f); });
export class Reel {
  // list(): [[milliseconds, camera, length]], it grows while the event runs
  constructor(el, load, list) { this.el = el; this.load = load; this.list = list; this.base = list()[0][0]; this.have = new Set(); this.shift = null; this.speed = 1; this.live = true; }
  async open() {
    const first = await this.load(this.list()[0]), type = `video/mp4; codecs="${codec(first)}"`, M = MS(), v = this.el; if (!this.live) return;
    if (!M) { if (!v.canPlayType(type)) throw Error('codec'); await this.whole(); return; }
    if (!M.isTypeSupported(type)) throw Error('codec');
    v.disableRemotePlayback = true; const m = this.source = new M(); v.src = this.url = URL.createObjectURL(m); await until(m, 'sourceopen', 5000); if (!this.live) return; if (m.readyState !== 'open') throw Error('The video did not open');
    this.buf = m.addSourceBuffer(type); this.long(); this.pump();
  }
  // A browser that cannot take pieces gets one ordinary file
  async whole() { const L = [...this.list()]; this.size = L.length; const data = []; for (const x of L) data.push([x[0], await this.load(x)]); if (!this.live) return; if (this.url) URL.revokeObjectURL(this.url); this.el.src = this.url = URL.createObjectURL(join(data)); }
  long() { const L = this.list(), e = L[L.length - 1], d = (e[0] + e[2] - this.base) / 1000; if (this.source.readyState === 'open' && !this.buf.updating && !(this.source.duration >= d)) this.source.duration = d; }
  async pump() {
    while (this.live) {
      const t = this.el.currentTime * 1000 + this.base, x = this.list().find((p) => !this.have.has(p[0]) && p[0] + p[2] > t - 200 && p[0] < t + Math.min(60, 10 + 8 * this.speed) * 1000);
      if (!x) { await new Promise((r) => { this.poke = r; setTimeout(r, 400); }); continue; }
      this.have.add(x[0]);
      try {
        const d = await this.load(x); if (!this.live) return; const shift = (x[0] - this.base) / 1000 - begins(d); if (this.shift == null || Math.abs(shift - this.shift) > .06) this.shift = shift;
        this.long(); await this.clear(t); if (!this.live || this.source.readyState !== 'open') return; this.buf.timestampOffset = this.shift; this.buf.appendBuffer(d); await until(this.buf, 'updateend', 5000);
      } catch (e) { if (e.name === 'QuotaExceededError') { this.have.delete(x[0]); await this.clear(t, 5); await new Promise((r) => setTimeout(r, 500)); } else { this.lost = e; } }
    }
  }
  // What was played long ago leaves the memory
  async clear(t, keep = 30) {
    const b = this.buf.buffered, end = this.el.currentTime - keep; if (!b.length || end <= b.start(0) + 1 || this.buf.updating) return;
    this.buf.remove(0, end); await until(this.buf, 'updateend', 3000); for (const p of this.list()) if (p[0] < this.base + end * 1000) this.have.delete(p[0]);
  }
  get now() { return this.base + this.el.currentTime * 1000; }
  async seek(t) {
    const v = this.el; if (!this.source && this.size !== this.list().length) await this.whole(); const s = Math.max(0, (t - this.base) / 1000 + .001);
    if (Math.abs(v.currentTime - s) > .05) { v.currentTime = s; } if (this.poke) this.poke(); for (let i = 0; i < 60 && this.live && !(v.readyState >= 2 && !v.seeking); i++) { if (this.lost) { const e = this.lost; this.lost = null; throw e; } await new Promise((r) => setTimeout(r, 100)); }
  }
  close() { this.live = false; if (this.poke) this.poke(); this.el.pause(); this.el.removeAttribute('src'); this.el.load(); if (this.url) URL.revokeObjectURL(this.url); }
}
