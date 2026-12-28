// The card for the key: make it, paste it, or say what is wrong.
import * as keys from './keys.js';
import { esc } from './words.js';
const ON_PHONE = 'It stays in this browser and is never sent to Home Assistant.';
export class KeyPanel {
  // done(key, publicText or null, replace) saves; skip() goes on without photos
  constructor(box, done, skip) { this.box = box; this.done = done; this.skip = skip; box.addEventListener('click', (e) => { const b = e.target.closest('[data-k]'); if (b) this.act(b.dataset.k).catch((x) => this.wrong(x)); }); }
  wrong(e) { const p = this.box.querySelector('.bad'); if (p) { p.textContent = (e && e.message) || 'Did not work'; p.hidden = false; } }
  html(title, text, body, buttons) { this.box.innerHTML = `<h2>${esc(title)}</h2><p>${esc(text)}</p>${body}<p class="bad" role="alert" hidden></p><div class="row">${buttons.map(([k, t, q]) => `<button type="button" class="btn${q ? ' q' : ''}" data-k="${k}">${t}</button>`).join('')}</div>`; }
  open(info, admin) {
    this.info = info; this.made = null; const field = '<textarea aria-label="Key" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="home-activity-1…"></textarea>';
    if (!crypto.subtle) return this.html('Open this page over https', 'The browser can only work with the key on a secure address. Open the page from the Home Assistant app or over your https address.', '', [['skip', 'Continue without photos', 1]]);
    if (info.key) return this.html('Photos are locked', 'This device has no key yet. Paste it from your password manager. ' + ON_PHONE, field, [['paste', 'Unlock'], ['skip', 'Continue without photos', 1], ...(admin ? [['lost', 'I lost the key', 1]] : [])]);
    if (!admin) return this.html('There is no key yet', 'An administrator has to create it. Until then no photos are taken.', '', [['skip', 'Continue', 1]]);
    this.html('Create the key', 'Photos are encrypted with it before they reach the disk. Only this key opens them again. No photos are taken before it exists.', '', [['make', 'Create key'], ['have', 'I have a key', 1], ['skip', 'Later', 1]]);
  }
  async act(what) {
    if (what === 'skip') return this.skip();
    if (what === 'have') { this.html('Paste your key', ON_PHONE, '<textarea aria-label="Key" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="home-activity-1…"></textarea>', [['first', 'Use this key'], ['skip', 'Later', 1]]); return; }
    if (what === 'lost') { this.html('Make a new key?', 'Look in your password manager and on your other devices first. New photos will use the new key. The photos that are there now stay locked, only the old key opens them. They are deleted after ' + this.info.days + ' days as usual. Every device needs the new key.', '', [['make', 'Make a new key'], ['back', 'Back', 1]]); return; }
    if (what === 'back') return this.open(this.info, true);
    if (what === 'make') {
      this.made = await keys.create();
      this.html('Save this key now', 'Put it into your password manager. It is shown only once. Without it nobody can open the photos, not even you.', `<textarea aria-label="Your new key" readonly></textarea><label class="ok"><input type="checkbox">I saved the key in my password manager</label>`, [['copy', 'Copy key'], ['use', 'Start taking photos', 1]]);
      this.box.querySelector('textarea').value = this.made.text; return;
    }
    if (what === 'copy') { const t = this.box.querySelector('textarea'); t.select(); try { await navigator.clipboard.writeText(t.value); } catch (e) { if (!document.execCommand('copy')) throw Error('Could not copy. Select the text and copy it by hand'); } this.box.querySelector('[data-k=copy]').textContent = 'Copied'; return; }
    if (what === 'use') { if (!this.box.querySelector('input').checked) throw Error('Save the key first, then tick the box'); await this.done(this.made.key, keys.publicText(this.made.key), !!this.info.key); this.close(); return; }
    const key = await keys.read(this.box.querySelector('textarea').value); if (what === 'paste' && key.id !== this.info.key) throw Error('This is another key. The photos here were made with key ' + this.info.key.slice(0, 6));
    await this.done(key, what === 'first' ? keys.publicText(key) : null); this.close();
  }
  close() { this.made = null; this.box.innerHTML = ''; }
}
