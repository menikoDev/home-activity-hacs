// One timeline for the whole day, like in a video editor: the day in small, then a track with pictures for every camera, under it the motion in its rooms, then the other rooms.
import { esc, hm, mb } from './words.js';
import { usage } from './usage.js';
import { inside } from './day.js';
const GAP = 4, OV = 40, RULE = 24, TR = 62, CLIP = 50, H = 24, Z = 18, ST = 54;
export const C = { motion: '#6ea8f5', rec: '#ffd36b', door: '#ff9d7a', sleep: '#c9a2ff', cam: '#5fd0b5', away: '#46557f', cloud: '#d5ddf5', disk: '#f08fc0' };

// Hours or minutes that fit, by the clock, so that the days with 23 and 25 hours are right
export function ticks(day, a, b, width, room = 62) {
  const step = [1, 5, 15, 30, 60, 180, 360].find((m) => width / ((b - a) / 60 / m) >= room) || 360, out = [];
  for (let k = step; k <= 1440; k += step) { const d = new Date(day * 1000); d.setMinutes(k); const t = d / 1000; if (t > a && t <= b) out.push([t, k === 1440 ? '24:00' : hm(t)]); }
  return out;
}
// Recordings of one camera as clips. Those that would cover each other share one picture. Returns [{ left, width, events, cover }]
export function clips(events, x, l, R, tw) {
  const G = []; for (const e of [...events].sort((p, q) => p.from - q.from)) { const g = G[G.length - 1]; if (g && x(e.from) - x(g.events[0].from) < tw + GAP) g.events.push(e); else G.push({ events: [e] }); }
  while (G.length > 1 && G.length * (tw + GAP) - GAP > R - l) { const g = G.pop(); G[G.length - 1].events.push(...g.events); }
  let end = l; for (const g of G) { g.left = Math.max(end, Math.min(R - tw, x(g.events[0].from))); end = g.left + tw + GAP; }
  // The last ones may have been pushed over the edge: back again
  let top = R + GAP; for (const g of [...G].reverse()) { g.left = Math.max(l, Math.min(g.left, top - GAP - tw)); const E = g.events, w = x(Math.max(...E.map((e) => e.b))) - g.left; g.width = Math.max(tw, Math.min(w, top - GAP - g.left)); top = g.left; g.cover = E.find((e) => e.door && e.away) || E.find((e) => e.away) || E.find((e) => e.door) || E[E.length - 1]; }
  return G;
}
// use: what was stored on this day, two rows under the tracks. view: [from, to], rooms: show those without a camera too, tracks: [{ id, name, list (when it was on), events }]
export function draw(day, view, W, tracks, rooms, now, use) {
  const small = W < 500, l = small ? 70 : 118, R = W - 6, [a, b] = view, whole = [day.start, day.end], cut = (t, n = small ? 9 : 16) => esc(t.length > n ? t.slice(0, n - 1) + '…' : t);
  const scale = ([p, q]) => (t) => l + (Math.max(p, Math.min(q, t)) - p) / (q - p) * (R - l), x = scale(view), X = scale(whole);
  const bars = (f, [p, q], list, y, h, c, r = 2, o = 1) => list.filter(([s, e]) => e >= p && s <= q).map(([s, e]) => { const w = Math.max(3, f(e) - f(s)); return `<rect x="${Math.min(f(s), R - w).toFixed(1)}" y="${y}" width="${w.toFixed(1)}" height="${h}" rx="${Math.min(r, w / 2).toFixed(1)}" fill="${c}" opacity="${o}"/>`; }).join('');
  const mine = (c) => (c.rooms || []).map((n) => day.lanes.find((r) => r.name === n)).filter(Boolean), tall = (c) => { const n = mine(c).length; return TR + (n ? n * Z + 4 : 0); }, own = new Set(tracks.flatMap((c) => mine(c).map((r) => r.name)));
  const rows = rooms ? day.lanes.filter((r) => !own.has(r.name)) : [], y0 = OV + 8 + RULE, ys = y0 + tracks.reduce((n, c) => n + tall(c), 0), y1 = ys + (use ? (use.cloud ? 2 : 1) * ST + 4 : 0), h = y1 + (rows.length ? (rows.length + 1) * H + 6 : 0) + 2, sleep = day.sleep.map((s) => [s.a, s.b]);
  // The cloud grows with everything that comes, bright is what came just then. The disk holds only what waits. One scale for both, so what leaves the one is seen in the other
  const stored = (u, y, px) => { const B = usage(u, day.start, Math.min(day.end, now), [1, 2, 3, 6, 12].find((k) => k * px >= 4) || 12), last = B[B.length - 1], top = Math.max(1e6, ...B.map((q) => Math.max(u.cloud ? q.sum : 0, q.disk || 0))), high = ST - 10; let s = '';
    const row = (name, note, at, f) => { const base = at + ST - 4; s += `<rect x="${l}" y="${at}" width="${R - l}" height="${ST - 4}" rx="6" fill="#141c38" opacity=".6"/><text class="n" x="${small ? 0 : 26}" y="${at + 21}">${name}</text><text class="z st" x="${small ? 0 : 26}" y="${at + 37}">${note}</text>`; for (const q of B) { if (q.b <= a || q.a >= b) continue; const X0 = x(q.a), X1 = x(Math.min(q.b, now)), w = Math.max(1, X1 - X0 - (X1 - X0 > 6 ? 1 : 0)); s += f(q, (from, to, c, o) => { const p = Math.max(2, (to - from) / top * high); return `<rect x="${X0.toFixed(1)}" y="${(base - from / top * high - p).toFixed(1)}" width="${w.toFixed(1)}" height="${p.toFixed(1)}" fill="${c}" opacity="${o}"/>`; }); } };
    if (u.cloud) row('Cloud', last ? (small || !u.total ? '' : mb(u.total) + ' · ') + '+' + mb(last.sum) : '', y, (q, r) => (q.sum > q.came ? r(0, q.sum - q.came, C.cloud, .4) : '') + (q.came ? r(q.sum - q.came, q.sum, C.cloud, 1) : ''));
    row(small ? 'Disk' : 'This disk', last && last.end !== null ? mb(last.end) : '', y + (u.cloud ? ST : 0), (q, r) => (q.disk ? r(0, q.disk, C.disk, 1) : '')); return s; };
  // The day in small, always all of it
  let o = `<text class="n" x="0" y="${OV / 2 + 5}">${small ? 'Day' : 'Whole day'}</text><rect x="${l}" width="${R - l}" height="${OV}" rx="7" fill="#141c38"/>` + bars(X, whole, day.away, 0, OV, C.away, 6, .8) + bars(X, whole, sleep, 5, 6, C.sleep, 3) + bars(X, whole, day.lanes.flatMap((r) => r.list), 16, 10, C.motion) + bars(X, whole, day.door, 2, OV - 4, C.door, 1) + bars(X, whole, day.shot.map((e) => [e.a, e.b]), OV - 9, 6, C.rec);
  // Under the tracks: nobody home, and what has not happened yet
  o += `<g transform="translate(0 ${OV + 8})">` + bars(x, view, day.away, RULE, h - y0, C.away, 0, .4) + '</g>';
  ticks(day.start, a, b, R - l).forEach(([t, n]) => { const p = x(t); o += `<path stroke="rgba(255,255,255,.1)" d="M${p.toFixed(1)} ${y0 - 4}V${h}"/><text x="${p.toFixed(1)}" y="${y0 - 9}" text-anchor="${p > R - 18 ? 'end' : 'middle'}">${n}</text>`; });
  const asleep = (r, y, n) => bars(x, view, day.sleep.filter((s) => s.room === r.name).map((s) => [s.a, s.b]), y, n, C.sleep, 3), out = []; let y2 = y0;
  tracks.forEach((c) => { const y = y2; y2 += tall(c); o += `<rect x="${l}" y="${y}" width="${R - l}" height="${tall(c) - 4}" rx="6" fill="#141c38" opacity=".6"/>` + bars(x, view, c.list, y + TR - 8, 4, C.cam); mine(c).forEach((r, j) => { const q = y + TR + j * Z; o += `<text class="z" x="${small ? 0 : 26}" y="${q + 11}">${r.name === c.name ? 'motion' : cut(r.name, small ? 12 : 15)}</text>` + bars(x, view, r.list, q + 2, 10, C.motion, 3) + asleep(r, q + 4, 6); }); const E = c.events.filter((e) => e.b >= a && e.a <= b), G = clips(E, x, l, R, small ? 66 : 88); o += bars(x, view, E.map((e) => [e.from, e.b]), y, 3, C.rec, 1); out.push({ ...c, y: y + 4, clips: G }); });
  if (use) o += stored(use, ys, (R - l) / ((b - a) / 300));
  if (rows.length) { o += `<text class="n" x="0" y="${y1 + 17}" style="font-weight:500">${own.size ? 'Other rooms' : 'Rooms'}</text>`; }
  rows.forEach((r, j) => { const y = y1 + H + j * H; o += `<text x="0" y="${y + 13}">${cut(r.name)}</text>` + bars(x, view, r.list, y + 3, 12, C.motion, 3) + asleep(r, y + 5, 8); });
  // A door open for a moment is a line, a longer time is a light band
  day.door.forEach((d) => { const wide = x(d[1]) - x(d[0]) > 8; o += bars(x, view, [d], y0 - 5, wide ? 4 : h - y0 + 5, C.door, 0, wide ? 1 : .55) + (wide ? bars(x, view, [d], y0, h - y0, C.door, 0, .14) : ''); });
  if (now < b) o += `<rect x="${x(now).toFixed(1)}" y="${y0}" width="${(R - x(now)).toFixed(1)}" height="${h - y0}" fill="#1f2a4d" opacity=".7"/>`; if (now < day.end) o += `<rect x="${X(now).toFixed(1)}" width="${(R - X(now)).toFixed(1)}" height="${OV}" rx="7" fill="#1f2a4d" opacity=".7"/>`;
  if (a > day.start || b < day.end) o += `<rect class="win" x="${X(a).toFixed(1)}" y="1" width="${Math.max(8, X(b) - X(a)).toFixed(1)}" height="${OV - 2}" rx="6" fill="rgba(255,255,255,.12)" stroke="#fff" stroke-width="2"/>`;
  const label = (g) => (g.events.length > 1 ? `${g.events.length} recordings, ${hm(g.events[0].a)} to ${hm(g.events[g.events.length - 1].a)}` : `${hm(g.cover.a)} ${g.cover.title}`);
  const html = out.map((c, k) => `<button type="button" class="tn" data-c="${esc(c.id)}" style="top:${c.y}px;height:${CLIP}px;width:${l - 8}px"${c.id ? '' : ' disabled'}>${small ? '' : `<i>${k + 1}</i>`}${cut(c.name, small ? 9 : 26)}</button>` + c.clips.map((g, i) => { const n = Math.max(1, Math.round(g.width / 88)); return `<button type="button" class="clip${g.events.some((e) => e.door) ? ' dr' : ''}" data-t="${k}" data-g="${i}" style="left:${g.left.toFixed(1)}px;top:${c.y}px;width:${g.width.toFixed(1)}px;height:${CLIP}px" aria-label="${esc(c.name + ', ' + label(g))}">${'<span></span>'.repeat(n)}<small>${g.events.length > 1 ? g.events.length + '×' : hm(g.cover.a)}</small></button>`; }).join('')).join('');
  return { l, W, h, x, own: own.size, more: day.lanes.some((r) => !own.has(r.name)), X, view, tracks: out, top: y0, over: OV, store: use ? [ys, y1] : null, at: (p) => a + Math.max(0, Math.min(1, (p - l) / (R - l))) * (b - a), day: (p) => day.start + Math.max(0, Math.min(1, (p - l) / (R - l))) * (day.end - day.start),
    html: `<svg viewBox="0 0 ${W} ${h}" height="${h}" role="img" aria-label="The day: motion, sleep, the entry door, nobody home, and the recordings of every camera">${o}</svg>${html}<div class="ph" style="top:${OV + 8}px;height:${h - OV - 8}px"><b></b></div><div class="po" style="height:${OV}px"></div>` };
}
// What was going on at one moment, in words
export function moment(day, t) {
  if (t > day.now) return 'Not yet'; const R = day.lanes.filter((l) => inside(l.list, t)).map((l) => l.name), Z = [...new Set(day.sleep.filter((s) => t >= s.a && t <= s.b).map((s) => s.room))];
  return [R.length ? 'Motion: ' + R.join(', ') : '', Z.length ? 'Asleep: ' + Z.join(', ') : '', inside(day.door, t) ? 'Entry door open' : '', inside(day.away, t) ? 'Nobody home' : ''].filter(Boolean).join(' · ') || 'Quiet';
}
