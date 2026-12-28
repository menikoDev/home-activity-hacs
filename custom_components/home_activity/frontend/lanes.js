// The day as lanes: rooms, sleep, the door, the cameras. Returns an SVG and its scale.
import { esc, hm } from './words.js';
const H = 26;
export function draw(day, W, now) {
  const small = W < 500, l = small ? 92 : 118, x = (t) => l + (Math.max(day.start, Math.min(day.end, t)) - day.start) / (day.end - day.start) * (W - l - 6);
  const rows = [...day.lanes.map((r) => r.name), 'Entry door'], y0 = rows.length * H + 30, h = y0 + day.cams.length * H + 26, cut = (t) => esc(t.length > (small ? 12 : 16) ? t.slice(0, small ? 11 : 15) + '…' : t);
  const bar = (a, b, y, c, z) => { const w = Math.max(3, x(b) - x(a)); return `<rect x="${Math.min(x(a), W - 6 - w).toFixed(1)}" y="${y}" width="${w.toFixed(1)}" height="${z}" rx="${Math.min(3, w / 2).toFixed(1)}" fill="${c}"/>`; };
  let o = day.away.map(([a, b]) => `<rect x="${x(a).toFixed(1)}" y="0" width="${Math.max(1, x(b) - x(a)).toFixed(1)}" height="${h - 22}" fill="#46557f" opacity=".45"/>`).join('');
  // By the clock, so that the days with 23 and 25 hours are right
  for (let k = small ? 6 : 3; k <= 24; k += small ? 6 : 3) { const d = new Date(day.start * 1000); d.setHours(k); const t = d / 1000; o += `<path stroke="rgba(255,255,255,.09)" d="M${x(t).toFixed(1)} 0v${h - 22}"/><text x="${x(t).toFixed(1)}" y="${h - 5}" text-anchor="${k === 24 ? 'end' : 'middle'}">${k === 24 ? '24:00' : hm(t)}</text>`; }
  rows.forEach((n, j) => {
    const y = j * H; o += `<text class="n" x="0" y="${y + 17}">${cut(n)}</text>`;
    if (j === rows.length - 1) { day.door.forEach(([a, b]) => { o += bar(a, b, y + 5, '#ff9d7a', 14); }); day.shot.forEach((e) => { o += bar(e.a, e.b, y + 21, '#ffd36b', 4); }); return; }
    day.lanes[j].list.forEach(([a, b]) => { o += bar(a, b, y + 5, '#6ea8f5', 14); }); day.sleep.filter((s) => s.room === n).forEach((s) => { o += bar(s.a, s.b, y + 8, '#c9a2ff', 8); });
  });
  o += `<text class="n" x="0" y="${y0 - 8}" style="font-weight:500">Cameras</text>`;
  day.cams.forEach((c, k) => { const y = y0 + k * H; o += `<text x="0" y="${y + 16}">${cut(c.name)}</text>`; c.list.forEach(([a, b]) => { o += bar(a, b, y + 6, '#5fd0b5', 10); }); });
  if (now < day.end) o += `<rect x="${x(now).toFixed(1)}" y="0" width="${Math.max(0, W - 6 - x(now)).toFixed(1)}" height="${h - 22}" fill="#141c38" opacity=".55"/>`;
  return { x, l, W, h, at: (p) => day.start + (p - l) / (W - l - 6) * (day.end - day.start), svg: `<svg viewBox="0 0 ${W} ${h}" height="${h}" role="img" aria-label="Motion and sleep in every room, the entry door, and when the cameras were on, over the day">${o}<path class="cu" stroke="#fff" stroke-width="2"/></svg>` };
}
