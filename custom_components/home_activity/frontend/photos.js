// Loads and decrypts photos. The open photo first, then its neighbours; only a few stay in memory.
import { decrypt } from './keys.js';
const KEEP = 80;
export class Photos {
  constructor(fetchFile) { this.fetchFile = fetchFile; this.key = null; this.map = new Map(); }
  setKey(key) { this.clear(); this.key = key; }
  clear() { for (const p of this.map.values()) p.then((u) => URL.revokeObjectURL(u), () => {}); this.map.clear(); }
  // The address of the picture. The same photo is never loaded twice at once
  get(event, [ms, camera]) {
    const id = `${event.id}|${ms}|${camera}`, old = this.map.get(id); if (old) { this.map.delete(id); this.map.set(id, old); return old; }
    const key = this.key, p = (async () => { const data = await this.fetchFile(`${event.id}/${ms}_${camera}.hap`); return URL.createObjectURL(new Blob([await decrypt(key, data, id)], { type: 'image/jpeg' })); })();
    p.catch(() => this.map.delete(id)); this.map.set(id, p);
    while (this.map.size > KEEP) { const [k, v] = this.map.entries().next().value; this.map.delete(k); v.then((u) => URL.revokeObjectURL(u), () => {}); }
    return p;
  }
  ahead(event, i, n = 3) { for (let k = i + 1; k <= i + n && k < event.photos.length; k++) this.get(event, event.photos[k]).catch(() => {}); }
}
