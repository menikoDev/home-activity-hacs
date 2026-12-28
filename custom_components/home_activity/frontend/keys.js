// The private key. It is made here, kept in this browser and never sent to Home Assistant.
// The browser keeps it in a form that can be used but not read out again.
const te = new TextEncoder(), S = () => crypto.subtle, EC = { name: 'ECDH', namedCurve: 'P-256' };
const b64 = (b) => btoa(String.fromCharCode(...new Uint8Array(b))), un64 = (t) => Uint8Array.from(atob(t), (c) => c.charCodeAt(0));
const url = (t) => t.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''), unurl = (t) => t.replace(/-/g, '+').replace(/_/g, '/');
export const PREFIX = 'home-activity-1.';

const db = () => new Promise((ok, no) => { const r = indexedDB.open('home_activity', 1); r.onupgradeneeded = () => r.result.createObjectStore('keys'); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
const ask = async (mode, work) => { const d = await db(); try { return await new Promise((ok, no) => { const r = work(d.transaction('keys', mode).objectStore('keys')); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); }); } finally { d.close(); } };
export const saved = () => ask('readonly', (s) => s.get('key'));
export const save = (key) => ask('readwrite', (s) => s.put(key, 'key'));
export const forget = () => ask('readwrite', (s) => s.delete('key'));

const idOf = async (point) => [...new Uint8Array(await S().digest('SHA-256', point))].slice(0, 8).map((b) => b.toString(16).padStart(2, '0')).join('');
const lock = async (jwk) => {
  const point = new Uint8Array([4, ...un64(unurl(jwk.x)), ...un64(unurl(jwk.y))]);
  return { priv: await S().importKey('jwk', jwk, EC, false, ['deriveBits']), point, id: await idOf(point) };
};

// text: what goes into the password manager. One line, with a check so that a cut or mistyped key is noticed
export async function create() {
  const pair = await S().generateKey(EC, true, ['deriveBits']), jwk = await S().exportKey('jwk', pair.privateKey), body = [jwk.d, jwk.x, jwk.y].join('.');
  return { text: PREFIX + body + '.' + url(b64(await S().digest('SHA-256', te.encode(body)))).slice(0, 6), key: await lock(jwk) };
}
export async function read(text) {
  const t = text.replace(/\s+/g, ''); if (!t.startsWith(PREFIX)) throw Error('This is not a Home Activity key. It begins with ' + PREFIX);
  const [d, x, y, sum, more] = t.slice(PREFIX.length).split('.'), body = [d, x, y].join('.');
  if (!sum || more !== undefined || url(b64(await S().digest('SHA-256', te.encode(body)))).slice(0, 6) !== sum) throw Error('The key is not complete or has a typing error');
  try { return await lock({ kty: 'EC', crv: 'P-256', d, x, y }); } catch (e) { throw Error('The browser does not accept this key'); }
}
export const publicText = (key) => b64(key.point);

// The file: "HAP1" | key id (8) | one-time public key (65) | nonce (12) | photo with its tag. See crypto.py
export async function decrypt(key, data, label) {
  const d = new Uint8Array(data); if (String.fromCharCode(...d.subarray(0, 4)) !== 'HAP1') throw Error('Not a photo file');
  const id = [...d.subarray(4, 12)].map((b) => b.toString(16).padStart(2, '0')).join(''); if (id !== key.id) throw Error('other key');
  const head = d.subarray(0, 77), point = d.subarray(12, 77), salt = new Uint8Array([...point, ...key.point]);
  const pub = await S().importKey('raw', point, EC, false, []), shared = await S().deriveBits({ name: 'ECDH', public: pub }, key.priv, 256);
  const aes = await S().deriveKey({ name: 'HKDF', hash: 'SHA-256', salt, info: te.encode('home_activity photo v1') }, await S().importKey('raw', shared, 'HKDF', false, ['deriveKey']), { name: 'AES-GCM', length: 256 }, false, ['decrypt']);
  return S().decrypt({ name: 'AES-GCM', iv: d.subarray(77, 89), additionalData: new Uint8Array([...head, ...te.encode(label)]) }, aes, d.subarray(89));
}
