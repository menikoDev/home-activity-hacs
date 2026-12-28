// What came to the cloud and what waited on the disk during one day. Pure functions, times in seconds.
import { hm, mb } from './words.js';

// Bars of n steps: came (to the cloud in this time), sum (since midnight), disk (the most that waited), end (what waits at its end). Null: not known
export function usage(u, start, end, n = 1) {
  const out = [], by = new Map(u.rows.map((r) => [r.t, r])), size = u.step * n; let sum = 0, level = u.before;
  for (let a = start; a < end; a += size) {
    const x = { a, b: a + size, came: 0, disk: level }; for (let t = a; t < x.b; t += u.step) { const r = by.get(t); if (!r) continue; x.came += r.c; if (r.d) { x.disk = Math.max(x.disk || 0, r.d[0]); level = r.d[1]; } }
    x.sum = sum += x.came; x.end = level; out.push(x);
  } return out;
}
// Megabytes of every camera, the most first: of one recording, or of all in some rows. [[camera, photos, video]]
export function sizes(rows, id) {
  const cams = new Map(); for (const r of rows) for (const [k, list] of Object.entries(r.r)) if (!id || k === id) for (const [c, [p, v]] of Object.entries(list)) if (c) { const s = cams.get(c) || [c, 0, 0]; cams.set(c, s); s[1] += p; s[2] += v; }
  return [...cams.values()].sort((a, b) => b[1] + b[2] - a[1] - a[2]);
}
// Five minutes in words
export function stored(u, t, start, names) {
  const a = start + Math.floor((t - start) / u.step) * u.step, x = usage(u, start, a + u.step).pop(); if (!x) return '';
  const who = sizes(u.rows.filter((r) => r.t === a)).map(([c, p, v]) => `${names(c)}: ${[v ? 'video ' + mb(v) : '', p ? 'photos ' + mb(p) : ''].filter(Boolean).join(', ')}`);
  return [`${hm(a)}–${hm(x.b)}`, u.cloud ? `to the cloud ${mb(x.came)}` : '', x.disk === null ? '' : x.disk > x.end ? `on this disk ${mb(x.disk)}, then ${mb(x.end)}` : `on this disk ${mb(x.end)}`, ...who].filter(Boolean).join(' · ');
}
