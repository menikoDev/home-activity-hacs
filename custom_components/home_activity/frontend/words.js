// Text and time for the page.
export const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => '&#' + c.charCodeAt(0) + ';');
const pad = (n) => String(n).padStart(2, '0');
export const hm = (t) => { const d = new Date(t * 1000); return pad(d.getHours()) + ':' + pad(d.getMinutes()); };
export const hms = (t) => hm(t) + ':' + pad(new Date(t * 1000).getSeconds());
export const long = (s) => (s < 60 ? Math.max(1, Math.round(s)) + ' s' : s < 3600 ? Math.round(s / 60) + ' min' : Math.floor(Math.round(s / 60) / 60) + ' h ' + Math.round(s / 60) % 60 + ' min');
// How far a photo is from the moment shown, in milliseconds. Photos come every few seconds, so a small gap says nothing
export const apart = (photo, t) => (Math.abs(t - photo) < 15000 ? '' : ` · ${long(Math.abs(t - photo) / 1000)} ${photo < t ? 'earlier' : 'later'}`);
export const dayName = (d) => d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
export const size = (b) => (b < 1e6 ? '< 1 MB' : b < 1e9 ? Math.round(b / 1e6) + ' MB' : (b / 1e9).toFixed(1) + ' GB');
export const mb = (b) => (!b ? '0 MB' : b < 1e5 ? '< 0.1 MB' : b < 1e7 ? (b / 1e6).toFixed(1) + ' MB' : size(b));
export const clock = (s) => { const n = Math.max(0, Math.round(s)), h = Math.floor(n / 3600), m = Math.floor(n / 60) % 60; return (h ? h + ':' + pad(m) : m) + ':' + pad(n % 60); };
