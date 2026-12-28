// Loads and decrypts photos and pieces of video. Nothing is loaded twice at once, only a few stay in memory.
import { decrypt } from './keys.js';
const PHOTOS = 90, PIECES = 40;
export const video = (x) => x.length > 2;
export class Files {
  constructor(fetchFile) { this.fetchFile = fetchFile; this.key = null; this.map = new Map(); this.pieces = new Map(); }
  setKey(key) { this.clear(); this.key = key; }
  clear() { for (const p of this.map.values()) p.then((u) => URL.revokeObjectURL(u), () => {}); this.map.clear(); this.pieces.clear(); }
  async open(event, [ms, camera, length]) {
    const key = this.key, movie = length !== undefined, data = await this.fetchFile(`${event.id}/${ms}_${camera}${movie ? '_' + length + '.hav' : '.hap'}`);
    return new Uint8Array(await decrypt(key, data, `${event.id}|${ms}|${camera}${movie ? '|' + length : ''}`));
  }
  keep(map, id, most, make, gone) {
    let p = map.get(id); if (p) { map.delete(id); map.set(id, p); return p; }
    p = make(); p.catch(() => map.delete(id)); map.set(id, p);
    while (map.size > most) { const [k, v] = map.entries().next().value; map.delete(k); if (gone) v.then(gone, () => {}); } return p;
  }
  // The address of a picture
  photo(event, x) { return this.keep(this.map, `${event.id}|${x}`, PHOTOS, async () => URL.createObjectURL(new Blob([await this.open(event, x)], { type: 'image/jpeg' })), (u) => URL.revokeObjectURL(u)); }
  // The bytes of a piece of video
  piece(event, x) { return this.keep(this.pieces, `${event.id}|${x}`, PIECES, () => this.open(event, x)); }
}
