// The little this page has to know about MP4. A piece is "ftyp moov" and then one or more "moof mdat", see pieces.py.
const word = (d, o) => ((d[o] << 24) | (d[o + 1] << 16) | (d[o + 2] << 8) | d[o + 3]) >>> 0, long = (d, o) => word(d, o) * 4294967296 + word(d, o + 4);
const name = (d, o) => String.fromCharCode(d[o], d[o + 1], d[o + 2], d[o + 3]), hex = (n) => n.toString(16).padStart(2, '0');
// [name, first byte of the content, end, first byte of the box]
export function boxes(d, a = 0, b = d.length) { const out = []; while (a + 8 <= b) { let n = word(d, a), h = 8; if (n === 1) { n = long(d, a + 8); h = 16; } if (n < h || a + n > b) break; out.push([name(d, a + 4), a + h, a + n, a]); a += n; } return out; }
const find = (d, path, a, b) => path.split('/').reduce((r, n) => r && boxes(d, r[1], r[2]).find((x) => x[0] === n), [0, a || 0, b || d.length]);
const need = (d, path) => { const r = find(d, path); if (!r) throw Error('This video is damaged'); return r; };

// What the browser is asked: can you play this?
export function codec(d) {
  const at = need(d, 'moov/trak/mdia/minf/stbl/stsd')[1] + 8, kind = name(d, at + 4), inner = boxes(d, at + 8 + 78, at + word(d, at)), c = inner.find((x) => x[0] === 'avcC' || x[0] === 'hvcC'); if (!c) return kind;
  const o = c[1]; if (c[0] === 'avcC') return `${kind}.${hex(d[o + 1])}${hex(d[o + 2])}${hex(d[o + 3])}`;
  // H.265: profile, compatible profiles backwards, tier and level, then the constraint bytes without the zeros at the end
  let bits = word(d, o + 2), back = 0; for (let i = 0; i < 32; i++) { back = (back * 2) + (bits & 1); bits >>>= 1; } const rest = [...d.subarray(o + 6, o + 12)]; while (rest.length && !rest[rest.length - 1]) rest.pop();
  return [kind, ['', 'A', 'B', 'C'][d[o + 1] >> 6] + (d[o + 1] & 31), back.toString(16), (d[o + 1] & 32 ? 'H' : 'L') + d[o + 12], ...rest.map((x) => x.toString(16))].join('.');
}
const ticks = (d) => { const o = need(d, 'moov/trak/mdia/mdhd')[1]; return word(d, o + (d[o] === 1 ? 20 : 12)); };
// Where this piece begins on the clock of its stream, in seconds
export function begins(d) { const x = need(d, 'moof/traf/tfdt'), o = x[1]; return (d[o] === 1 ? long(d, o + 4) : word(d, o + 4)) / ticks(d); }

function samples(d) {
  const S = ticks(d), trex = need(d, 'moov/mvex/trex')[1], out = [];
  for (const m of boxes(d).filter((x) => x[0] === 'moof')) {
    let len = word(d, trex + 12), size = word(d, trex + 16), flag = word(d, trex + 20); const traf = find(d, 'traf', m[1], m[2]);
    for (const [n, o] of boxes(d, traf[1], traf[2])) {
      const f = word(d, o) & 0xffffff; let p = o + 8;
      if (n === 'tfhd') { if (f & 1) p += 8; if (f & 2) p += 4; if (f & 8) { len = word(d, p); p += 4; } if (f & 16) { size = word(d, p); p += 4; } if (f & 32) flag = word(d, p); }
      if (n !== 'trun') continue; const count = word(d, o + 4); let at = m[3], one = null; if (f & 1) { at += word(d, p) | 0; p += 4; } else at = m[2] + 8; if (f & 4) { one = word(d, p); p += 4; }
      for (let i = 0; i < count; i++) {
        const s = { len, size, flag: i || one == null ? flag : one, off: 0, at }; if (f & 256) { s.len = word(d, p); p += 4; } if (f & 512) { s.size = word(d, p); p += 4; } if (f & 1024) { s.flag = word(d, p); p += 4; } if (f & 2048) { s.off = word(d, p) | 0; p += 4; }
        out.push({ data: d.subarray(s.at, s.at + s.size), sec: s.len / S, off: s.off / S, key: !(s.flag & 0x10000) }); at += s.size;
      }
    }
  }
  return out;
}
const num = (...v) => { const o = new Uint8Array(v.length * 4), w = new DataView(o.buffer); v.forEach((x, i) => w.setUint32(i * 4, x >>> 0)); return o; };
const cat = (l) => { const o = new Uint8Array(l.reduce((n, x) => n + x.length, 0)); let p = 0; for (const x of l) { o.set(x, p); p += x.length; } return o; };
const box = (n, ...parts) => { const c = cat(parts); return cat([num(c.length + 8), Uint8Array.from(n, (x) => x.charCodeAt(0)), c]); };
const runs = (v) => v.reduce((o, x) => { const l = o[o.length - 1]; if (l && l[1] === x) l[0]++; else o.push([1, x]); return o; }, []);

// All pieces of one camera as one ordinary MP4, which every player and every messenger opens. list: [[milliseconds, bytes]]
export function join(list) {
  const d = list[0][1], T = 90000, all = [], base = list[0][0];
  // A hole in the recording stays a hole: the last picture before it stands still, so that the times are right
  for (const [ms, data] of list) { const s = samples(data), now = all.reduce((n, x) => n + x.sec, 0), hole = (ms - base) / 1000 - now; if (all.length && hole > .05) all[all.length - 1].sec += hole; all.push(...s); }
  const len = all.map((s) => Math.max(1, Math.round(s.sec * T))), whole = len.reduce((a, b) => a + b, 0), old = (p) => { const x = need(d, p); return d.slice(x[3], x[2]); };
  const timed = (p, at, value, ts) => { const b = old(p), one = b[8] === 1, w = new DataView(b.buffer), o = 8 + (one ? at + 8 : at); if (ts) w.setUint32(o - 4, ts); if (one) { w.setUint32(o, 0); w.setUint32(o + 4, value); } else w.setUint32(o, value); return b; };
  const stbl = (off) => box('stbl', old('moov/trak/mdia/minf/stbl/stsd'), box('stts', num(0, runs(len).length, ...runs(len).flat())),
    ...(all.some((s) => s.off) ? [(() => { const r = runs(all.map((s) => Math.round(s.off * T))); return box('ctts', num(0x1000000, r.length, ...r.flat())); })()] : []),
    (() => { const k = all.map((s, i) => (s.key ? i + 1 : 0)).filter(Boolean); return box('stss', num(0, k.length, ...k)); })(), box('stsc', num(0, 1, 1, all.length, 1)), box('stsz', num(0, 0, all.length, ...all.map((s) => s.data.length))), box('stco', num(0, 1, off)));
  const ftyp = box('ftyp', Uint8Array.from('isom', (x) => x.charCodeAt(0)), num(512), Uint8Array.from('isomiso2mp41', (x) => x.charCodeAt(0)));
  const moov = (off) => box('moov', timed('moov/mvhd', 16, whole, T), box('trak', timed('moov/trak/tkhd', 20, whole), box('mdia', timed('moov/trak/mdia/mdhd', 16, whole, T), old('moov/trak/mdia/hdlr'), box('minf', old('moov/trak/mdia/minf/vmhd'), old('moov/trak/mdia/minf/dinf'), stbl(off)))));
  const size = all.reduce((n, s) => n + s.data.length, 0), head = moov(0); return new Blob([ftyp, moov(ftyp.length + head.length + 8), num(size + 8), 'mdat', ...all.map((s) => s.data)], { type: 'video/mp4' });
}
