// Menu panel (Move / Layers / Search / Tools) and the selection info panel. Same canvas on screen and in VR.
// Adapted from Shoul3er-vr js/menu.js.
import { Panel } from './panel.js';
import { LAYERS } from './anatomy.js';
import { GRAB_MODES } from './forearm.js';

const KEYS = ['ABCDEFGHI', 'JKLMNOPQR', 'STUVWXYZ-'];
const PRESETS = [['Full extension', 'extension (anatomical position)'], ['90° pronation', '90 pronation'],
  ['90° neutral', '90 neutral'], ['90° supination', '90 supination']];
const LAYER_LABEL = Object.fromEntries(LAYERS);
const pct = (v) => Math.round(v * 100) + '%';

export class Menus {
  constructor(app) {
    this.app = app; this.tab = 'move'; this.query = ''; this.page = 0;
    this.menu = new Panel(640, 900, 0.22);
    this.info = new Panel(640, 330, 0.22);
    this.refresh();
  }
  get A() { return this.app.anatomy; }
  refresh() { if (!this.menu.drag) this.buildMenu(); this.buildInfo(); }

  buildMenu() {
    const p = this.menu; p.clear();
    [['move', 'Move'], ['layers', 'Layers'], ['search', 'Search'], ['tools', 'Tools']].forEach(([k, l], i) =>
      p.button(15 + i * 154, 12, 148, 56, l, () => { this.tab = k; this.refresh(); }, { active: this.tab === k, size: 26 }));
    this['tab_' + this.tab](p);
    if (this.app.inXR()) {   // bottom row in the headset: passthrough room, VR <-> passthrough, exit
      const X = this.app.xr, ar = X.mode === 'immersive-ar', B = [];
      if (ar) B.push([X.room === 'dim' ? 'Room: dimmed' : 'Room: clear', () => { X.setRoom(X.room === 'dim' ? 'clear' : 'dim'); this.refresh(); }]);
      if (ar || X.arOK) B.push([ar ? 'Full VR' : 'Passthrough', () => X.switchTo(ar ? 'immersive-vr' : 'immersive-ar')]);
      B.push(['Exit VR', () => this.app.exitXR()]);
      const w = (610 - 10 * (B.length - 1)) / B.length;
      B.forEach(([l, f], i) => p.button(15 + i * (w + 10), 828, w, 60, l, f,
        { size: 22, active: l === 'Exit VR', color: '#b03030' }));
    }
    p.draw();
  }

  tab_move(p) {
    const R = this.app.rig; let y = 90;
    if (!R || !R.ok) { p.text(20, 120, 'Rig not loaded (data/rig.json).', { size: 22 }); return; }
    const row = (label, v, [lo, hi], set, sign) => {
      p.text(20, y + 14, label, { size: 22, bold: true });
      p.text(625, y + 14, (sign && v > 0 ? '+' : '') + Math.round(v) + '°', { size: 24, align: 'right' });
      const val = p.items[p.items.length - 1];
      p.slider(15, y + 36, 610, 56, (v - lo) / (hi - lo), (t) => {
        const x = lo + t * (hi - lo); set(x); val.label = (sign && x > 0 ? '+' : '') + Math.round(x) + '°';
      });
      y += 108;
    };
    row('Elbow flexion (0 = straight)', R.flex, R.range.flex, (x) => R.set(x, R.rot));
    row('Forearm: pronation − / supination +', R.rot, R.range.rot, (x) => R.set(R.flex, x), true);
    p.text(20, y, `Full pronation ${R.range.rot[0]}°, full supination +${R.range.rot[1]}°, 0 = thumb up.`, { size: 18, color: '#9aa' });
    y += 34;
    p.text(20, y + 10, 'Presets', { size: 22, bold: true }); y += 30;
    PRESETS.forEach(([t, k], i) => {
      const v = R.presets[k]; if (!v) return;
      const on = Math.abs(R.flex - v[0]) < 0.5 && Math.abs(R.rot - v[1]) < 0.5;
      p.button(15 + (i % 2) * 310, y + Math.floor(i / 2) * 70, 300, 62, t, () => { R.animateTo(v[0], v[1]); }, { active: on, size: 24 });
    });
    y += 140;
    const G = this.app.forearm, A = this.A;
    if (G) {
      p.text(20, y + 10, 'Hold the forearm to move it', { size: 22, bold: true }); y += 30;
      GRAB_MODES.forEach(([k, l], i) => p.button(15 + i * 154, y, 146, 54, l, () => { G.mode = k; this.refresh(); },
        { active: G.mode === k, size: 20 }));
      y += 62;
      p.text(20, y + 8, this.app.inXR() ? 'Squeeze the grip with the controller on the forearm (or point at it with the right hand).'
        : 'Drag the forearm: flexion. Shift + drag: pronation / supination.', { size: 17, color: '#9aa', wrap: 600, maxLines: 2 });
      y += 60;
    }
    p.text(20, y + 10, 'Side', { size: 22, bold: true });
    [['Right elbow', false], ['Left elbow (mirror)', true]].forEach(([l, left], i) => p.button(110 + i * 260, y - 14, 250, 50, l,
      () => this.app.setSide(left), { active: A.left === left, size: 21 }));
    y += 48;
    p.text(20, y + 6, 'Humerus fixed. Axes: flexion through capitellum + trochlea centres; rotation radial head → ulnar head.',
      { size: 16, color: '#9aa', wrap: 600, maxLines: 2 });
  }

  tab_layers(p) {
    const A = this.A; let y = 86;
    p.text(300, y + 10, 'ghost (opacity)', { size: 18, color: '#9aa' }); y += 26;
    for (const [k] of LAYERS) {
      const L = A.layers[k];
      p.button(15, y, 265, 56, (L.on ? '✓ ' : '   ') + L.label, () => { A.setLayer(k, !L.on); this.refresh(); },
        { active: L.on, size: 22 });
      p.text(625, y + 28, pct(L.opacity), { size: 20, align: 'right' });
      const lab = p.items[p.items.length - 1];
      p.slider(300, y, 255, 56, L.opacity, (v) => { A.setLayerOpacity(k, v); lab.label = pct(v); });
      y += 66;
    }
    p.text(20, y + 14, 'Fascia is hidden at start: find it in Search.', { size: 18, color: '#9aa' }); y += 40;
    p.button(15, y, 300, 60, 'Show all', () => { A.showAll(); this.refresh(); });
    p.button(325, y, 300, 60, 'Reset view', () => this.app.resetView());
  }

  tab_search(p) {
    const A = this.A, res = A.search(this.query), per = 6;
    this.page = Math.min(this.page, Math.max(0, Math.ceil(res.length / per) - 1));
    p.text(20, 105, '🔍 ' + (this.query || 'type a name…'), { size: 26, color: this.query ? '#fff' : '#889' });
    p.text(625, 105, res.length + ' found', { size: 18, align: 'right', color: '#9aa' });
    let y = 135;
    res.slice(this.page * per, this.page * per + per).forEach((s) => {
      p.button(15, y, 540, 46, (s.hidden ? '(hidden) ' : '') + s.name, () => { A.select(s); this.refresh(); },
        { size: 20, active: A.selected === s });
      y += 52;
    });
    p.button(565, 135, 60, 150, '▲', () => { this.page = Math.max(0, this.page - 1); this.refresh(); });
    p.button(565, 293, 60, 150, '▼', () => { this.page++; this.refresh(); });
    y = 455;
    const type = (ch) => { this.query += ch; this.page = 0; this.refresh(); };
    KEYS.forEach((row) => {
      [...row].forEach((ch, i) => p.button(15 + i * 68, y, 62, 62, ch, () => type(ch.toLowerCase()), { size: 26 }));
      y += 70;
    });
    p.button(15, y, 300, 62, 'Space', () => type(' '));
    p.button(325, y, 145, 62, '⌫', () => { this.query = this.query.slice(0, -1); this.refresh(); });
    p.button(480, y, 145, 62, 'Clear', () => { this.query = ''; this.page = 0; this.refresh(); });
  }

  tab_tools(p) {
    const A = this.A, c = A.clip; let y = 90;
    p.text(20, y + 10, 'Cutting plane', { size: 22, bold: true }); y += 34;
    ['off', 'axial', 'sagittal', 'coronal'].forEach((m, i) =>
      p.button(15 + i * 154, y, 146, 56, m[0].toUpperCase() + m.slice(1), () => { A.setClip(m); this.refresh(); },
        { active: c.mode === m, size: 22 }));
    y += 68;
    p.slider(15, y, 460, 56, c.pos, (v) => { c.pos = v; A.updateClip(); });
    p.button(490, y, 135, 56, 'Flip', () => { c.flip = !c.flip; A.updateClip(); this.refresh(); }, { active: c.flip });
    y += 64;
    p.text(20, y + 8, 'Planes are fixed to the humerus (model axes). In VR the right thumbstick also moves the plane.',
      { size: 18, color: '#9aa', wrap: 600 }); y += 60;
    const H = this.app.hover;
    p.button(15, y, 610, 56, 'Names on pointing: ' + (H.on ? 'ON' : 'off'), () => { H.on = !H.on; this.refresh(); },
      { active: H.on }); y += 70;
    p.button(15, y, 300, 60, 'Show all', () => { A.showAll(); this.refresh(); });
    p.button(325, y, 300, 60, 'Reset view', () => this.app.resetView()); y += 80;
    const st = this.app.stats || {};
    p.text(20, y, `${A.structs.length} structures · ${Math.round((st.tris || 0) / 1000)}k triangles` +
      (this.app.picker ? ` · last pick ${this.app.picker.ms.toFixed(1)} ms` : ''), { size: 18, color: '#9aa' });
    p.text(625, 800, this.app.fps ? this.app.fps + ' fps' : '', { size: 18, align: 'right', color: '#9aa' });
  }

  buildInfo() {
    const p = this.info, A = this.A, s = A.selected; p.clear();
    if (!s) {
      p.text(20, 60, this.app.inXR() ? 'Point the right controller at a structure to see its name; pull the trigger to select it.'
        : 'Point the mouse at a structure to see its name; click to select it.', { size: 24, wrap: 600, color: '#bbb' });
      p.button(15, 250, 300, 62, 'Show all', () => { A.showAll(); this.refresh(); });
    } else {
      p.text(20, 36, s.name, { size: 30, bold: true, wrap: 560, maxLines: 2 });
      p.button(575, 12, 50, 50, '✕', () => { A.select(null); this.refresh(); });
      p.text(20, 120, 'Layer: ' + LAYER_LABEL[s.layer] + ' · ' + (s.status || ''), { size: 21, color: '#bcd' });
      p.text(20, 150, 'Source: ' + (s.source || 'Z-Anatomy'), { size: 18, color: '#99a', wrap: 600, maxLines: 1 });
      const mw = s.moves_with;
      if (mw) p.text(20, 182, 'Moves with: ' + Object.entries(mw).filter(([k]) => k !== 'rule')
        .map(([k, v]) => k + ' ' + Math.round(v * 100) + '%').join(', '), { size: 19, color: '#ffd27a', wrap: 600, maxLines: 1 });
      if (s.status === 'built') p.text(20, 212, 'Built from published footprints (data/ligaments.json)', { size: 18, color: '#ffb02e' });
      const b = [[s.hidden ? 'Show' : 'Hide', () => A.toggleHide(s)], ['Ghost', () => A.toggleGhost(s)],
        ['Isolate', () => A.isolate(s)], ['Show all', () => A.showAll()], ['Focus', () => this.app.focus(s)]];
      b.forEach(([l, f], i) => p.button(15 + i * 123, 240, 116, 72, l, () => { f(); this.refresh(); },
        { size: 22, active: (l === 'Ghost' && s.ghost) || (l === 'Isolate' && !!A.isolated) }));
    }
    p.draw();
  }

  // physical keyboard on desktop
  key(e) {
    if (this.tab !== 'search') return;
    if (e.key === 'Backspace') this.query = this.query.slice(0, -1);
    else if (e.key.length === 1 && /[\w \-]/.test(e.key)) this.query += e.key.toLowerCase();
    else return;
    this.page = 0; this.refresh();
  }
}
