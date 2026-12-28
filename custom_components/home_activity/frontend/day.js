// One day from the history of Home Assistant and the list of events. Pure functions, times in seconds.
export const midnight = (d) => { const x = new Date(d); x.setHours(0, 0, 0, 0); return x; };
export const plusDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };

// The answer of history/history_during_period (short form) → [[from, to, attributes]] while the state is wanted
export function spans(rows, wanted, start, end) {
  const out = []; let open = null, at = null;
  (rows || []).forEach((r) => {
    const t = Math.max(start, r.lc != null ? r.lc : r.lu), on = wanted(r.s); if (r.a) at = r.a;
    if (on && !open) open = [t, end, r.a || at]; else if (!on && open) { open[1] = t; if (t > open[0]) out.push(open); open = null; }
  });
  if (open && end > open[0]) out.push(open); return out;
}
// Short gaps between two spans are the same visit
export const join = (list, gap) => list.reduce((o, s) => { const l = o[o.length - 1]; if (l && s[0] - l[1] <= gap) l[1] = Math.max(l[1], s[1]); else o.push([...s]); return o; }, []);
export const total = (list) => list.reduce((n, [a, b]) => n + b - a, 0);
export const inside = (list, t) => list.some(([a, b]) => t >= a && t <= b);

const PLACE = { bed: 'In the bed', sofa: 'On the sofa', floor: 'On the floor' };
export const place = (a) => PLACE[(a || {}).place] || (a && a.place ? String(a.place) : '');
const WHY = { door: 'Door opened', motion: 'Motion', record: 'Started by hand', check: 'Check photos' };

export function build(info, history, events, start, end) {
  const on = (s) => s === 'on', H = (id, w = on) => spans(history[id], w, start, end), rooms = new Map(), sleep = [], room = (n) => rooms.get(n) || rooms.set(n, []).get(n);
  for (const m of info.motion) room(m.room).push(...H(m.entity));
  for (const s of info.asleep) { room(s.room); for (const [a, b, at] of join(H(s.entity), 300)) sleep.push({ room: s.room, a, b, place: place(at) }); }
  const lanes = [...rooms].map(([name, list]) => ({ name, list: join(list.sort((x, y) => x[0] - y[0]), 120) }));
  // The same with short pauses only: where to look at this second
  const moves = new Map([...rooms].map(([name, list]) => [name, join(list, 10)]));
  // Where nothing is known, people may be home or not: the day shows only what was surely "away"
  const away = H(info.home, (s) => s === 'off'), door = info.door ? H(info.door) : [], ends = (e) => Math.min(end, e.end || Date.now() / 1000);
  const cams = [...info.cameras.map((c) => ({ id: c.id, name: c.name, rooms: c.rooms || [], list: join(H(c.closed || c.power || c.entity, c.closed ? (s) => s === 'off' : c.power ? on : (s) => !['unavailable', 'unknown'].includes(s)), 5) })), ...info.watched.map((c) => ({ id: '', name: c.name, list: join(H(c.entity), 5) }))];
  const all = events.map((e) => ({ kind: e.reason === 'check' ? 'check' : 'photo', id: e.id, a: Math.max(start, e.start), b: ends(e), from: Math.max(start, Math.min(e.start, ((e.video || [])[0] || [Infinity])[0] / 1000)), title: WHY[e.reason] || e.reason, sub: e.reason === 'check' ? 'Every 10 minutes' : e.guard && e.home ? 'Guard was on' : e.home ? 'Somebody home' : 'Nobody home', door: e.reason === 'door', away: !e.home, running: !e.end, event: e })), shot = all.filter((e) => e.kind === 'photo');
  const list = [...all, ...lanes.flatMap((l) => l.list.map(([a, b]) => ({ kind: 'motion', id: l.name + a, a, b, title: l.name, sub: 'Motion', room: l.name, away: inside(away, a + 1) }))),
    ...sleep.map((s) => ({ kind: 'sleep', id: 's' + s.room + s.a, a: s.a, b: s.b, title: s.room + ' · asleep', sub: s.place || 'Asleep', room: s.room })),
    // A door that opened while nothing was recorded is told too
    ...door.filter(([a]) => !shot.some((e) => a >= e.a - 5 && a <= e.b)).map(([a, b]) => ({ kind: 'door', id: 'd' + a, a, b, title: 'Entry door opened', sub: 'Not recorded', door: true, away: inside(away, a) }))];
  return { start, end, lanes, moves, sleep, away, door, cams, shot, list: list.filter((e) => e.b > start && e.a < end).sort((x, y) => y.a - x.a) };
}
export const FILTER = { all: () => true, photo: (e) => !!e.event, door: (e) => e.door, away: (e) => e.away };
// Movements without a picture stand together, so that the recordings are easy to find
export function group(list) {
  const out = []; for (const e of list) { const l = out[out.length - 1]; if (e.kind === 'motion' && l && l.few) l.few.push(e); else out.push(e.kind === 'motion' ? { few: [e] } : e); }
  return out.map((g) => { if (!g.few) return g; const L = g.few; if (L.length < 3) return L; return { many: L, id: 'g' + L[L.length - 1].id, a: Math.min(...L.map((e) => e.a)), b: Math.max(...L.map((e) => e.b)), title: [...new Set(L.map((e) => e.title))].join(', ') }; }).flat();
}
