// Session 5 headless test of the viewer (index.html + src/). Not part of the site.
// Needs Playwright (pre-installed) and a local three@0.170.0 (the CDN is blocked in the cloud session):
//   (cd data/raw/node3 && npm init -y && npm install three@0.170.0)
// Run from the repo root:  node tools/check_viewer.mjs     (serves the repo itself on 127.0.0.1:8766)
// Checks: loads without errors, all structures, the pose of every preset against tools/rig_axes.py pose()
// (Python, run here), skinned vertices against the bone matrices, picking, menu presets, cutting plane, pixels drawn.
import { createRequire } from 'module'; const { chromium } = createRequire(import.meta.url)('playwright');
import { spawn, spawnSync } from 'child_process';
import fs from 'fs';

const PORT = 8766, HOST = `http://127.0.0.1:${PORT}`, THREE_DIR = 'data/raw/node3/node_modules/three/';
const srv = spawn('python3', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { stdio: 'ignore' });
await new Promise((r) => setTimeout(r, 800));
const rig = JSON.parse(fs.readFileSync('data/rig.json')), L = JSON.parse(fs.readFileSync('data/landmarks.json')).points;
const MARKS = ['radial_styloid', 'radial_head_centre', 'coronoid_tip', 'ulnar_head_centre', 'radial_tuberosity'];

// expected landmark positions from the Python rig (tools/rig_axes.py), model frame
const py = spawnSync('python3', ['-I', '-c', `
import sys, json; sys.path.insert(0, 'tools'); import numpy as np; from rig_axes import pose
rig = json.load(open('data/rig.json')); P = json.load(open('data/landmarks.json'))['points']
BONE = dict(radial_styloid='radius', radial_head_centre='radius', radial_tuberosity='radius', coronoid_tip='ulna', ulnar_head_centre='ulna')
out = {}
for name, (f, r) in rig['presets'].items():
    M = pose(rig, f, r); out[name] = {k: (M[b] @ np.r_[P[k], 1])[:3].tolist() for k, b in BONE.items()}
print(json.dumps(out))`], { encoding: 'utf8' });
if (py.status) { console.log(py.stderr); process.exit(1); }
const expect = JSON.parse(py.stdout);
// fix B: nerve vertices with the corrective shapes (tools/corrective.py + rig_axes.skin), incl. between two keys
const pyc = spawnSync('python3', ['-I', '-c', `
import sys, json; sys.path.insert(0, 'tools'); import numpy as np, rig_axes, corrective as CO
rig = json.load(open('data/rig.json')); t = np.load('data/raw/rig_rest.npz'); names = list(t['names']); D = CO.load()
out = {}
for nm in ('Median nerve', 'Radial nerve'):
    i = names.index(nm); U, W = t['U%d' % i], t['W%d' % i]; s = np.arange(0, len(U), max(1, len(U) // 100))
    o = {'rest': U[s].tolist()}
    for f in (90, 102, 140):
        w = CO.influences(rig['flexion']['rest_deg'], f)
        o[str(f)] = rig_axes.skin(rig_axes.pose(rig, f, 0), W[s], CO.rest(U[s], D[i][:, s] if i in D else None, w),
                                  rig['joints']['names']).tolist()
    out[nm] = o
print(json.dumps(out))`], { encoding: 'utf8', maxBuffer: 1 << 26 });
if (pyc.status) { console.log(pyc.stderr); process.exit(1); }
const corrExpect = JSON.parse(pyc.stdout);

const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 1000, height: 750 } });
const errs = [];
p.on('console', (m) => { if ((m.type() === 'error' || m.type() === 'warning') && !/ReadPixels/.test(m.text())) errs.push(m.type() + ': ' + m.text().slice(0, 200)); });
p.on('pageerror', (e) => errs.push('pageerror: ' + e.message.slice(0, 300)));
await p.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**', (r) => {
  const f = THREE_DIR + r.request().url().split('three@0.170.0/')[1];
  r.fulfill({ body: fs.readFileSync(f), contentType: 'text/javascript' });
});
await p.goto(HOST + '/index.html');
const t0 = Date.now();
try { await p.waitForFunction(() => window.app && window.app.ready, null, { timeout: 120000 }); }
catch (e) { console.log('LOAD FAILED\n' + errs.join('\n')); srv.kill(); process.exit(1); }
const loadS = (Date.now() - t0) / 1000;

const res = await p.evaluate(async ({ expect, L, MARKS, corrExpect }) => {
  const A = app.anatomy, R = app.rig, r = { poses: {} }, wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
  const THREE = A.root.constructor.prototype.constructor && (await import('three'));
  r.structures = A.structs.length; r.tris = app.stats.tris;
  r.layers = Object.fromEntries(Object.entries(A.layers).map(([k, v]) => [k, A.structs.filter((s) => s.layer === k).length]));
  const inv = new THREE.Matrix4(), model = (bone) => {   // bone change from rest, model frame
    A.center.updateMatrixWorld(true);
    const toModel = inv.copy(A.center.matrixWorld).invert();
    return toModel.clone().multiply(R.bone[bone].matrixWorld).multiply(R.restW[bone].clone().invert());
  };
  const radius = A.structs.find((s) => s.name === 'Radius'), ulna = A.structs.find((s) => s.name === 'Ulna');
  for (const [name, [f, ro]] of Object.entries(R.presets)) {
    R.set(f, ro); A.root.updateMatrixWorld(true);
    let worst = 0;
    for (const k of MARKS) {
      const bone = /radial/.test(k) ? 'radius' : 'ulna';
      const got = new THREE.Vector3(...L[k]).applyMatrix4(model(bone));
      worst = Math.max(worst, got.distanceTo(new THREE.Vector3(...expect[name][k])) * 1000);
    }
    // skinned bone vertices (proxy positions) vs the bone matrix applied to the rest vertex
    let skin = 0;
    for (const [s, bone] of [[radius, 'radius'], [ulna, 'ulna']]) for (const m of s.meshes) {
      const pos = app.picker.posed(m).pos, rest = m.geometry.attributes.position;
      const toW = m.matrixWorld, D = model(bone), c2w = A.center.matrixWorld;
      for (let i = 0; i < rest.count; i += 37) {
        const a = new THREE.Vector3().fromArray(pos, i * 3).applyMatrix4(toW);
        const e = new THREE.Vector3().fromBufferAttribute(rest, i).applyMatrix4(m.bindMatrix).applyMatrix4(D).applyMatrix4(c2w);
        skin = Math.max(skin, a.distanceTo(e) * 1000);
      }
    }
    // every posed vertex must lie inside the conservative posed sphere used to skip meshes when picking
    let out = 0;
    for (const s of A.structs) for (const m of s.meshes) {
      const q = app.picker.posed(m), c = q.posedSphere.center, rr = q.posedSphere.radius;
      for (let i = 0; i < q.pos.length; i += 3) out = Math.max(out, Math.hypot(q.pos[i] - c.x, q.pos[i + 1] - c.y, q.pos[i + 2] - c.z) - rr);
    }
    r.poses[name] = { landmark_mm: +worst.toFixed(4), skin_mm: +skin.toFixed(4), sphere_out_mm: +(out * 1000).toFixed(4) };
  }
  // fix B corrective shapes: CPU-posed nerve vertices (picker, same maths as the GPU) vs Python, nearest rest vertex
  r.corr = { morphMeshes: R.morphs.length };
  const toModel = new THREE.Matrix4().copy(A.center.matrixWorld).invert();
  for (const [nm, E] of Object.entries(corrExpect)) {
    const s = A.structs.find((x) => x.name === nm), pts = [];
    for (const m of s.meshes) { const g = m.geometry.attributes.position;
      for (let i = 0; i < g.count; i++) pts.push([m, i, new THREE.Vector3().fromBufferAttribute(g, i).applyMatrix4(m.bindMatrix)]); }
    const near = E.rest.map((x) => { const v = new THREE.Vector3(...x); let b = null, bd = 1e9;
      for (const q of pts) { const d = q[2].distanceTo(v); if (d < bd) { bd = d; b = q; } } return [b, bd]; });
    const res = { rest_match_mm: +(Math.max(...near.map((x) => x[1])) * 1000).toFixed(3) };
    for (const f of ['90', '102', '140']) {
      R.set(+f, 0); A.root.updateMatrixWorld(true); let worst = 0, moved = 0;
      near.forEach(([[m, i]], k) => { const pos = app.picker.posed(m).pos;
        const got = new THREE.Vector3().fromArray(pos, i * 3).applyMatrix4(m.matrixWorld).applyMatrix4(toModel);
        worst = Math.max(worst, got.distanceTo(new THREE.Vector3(...E[f][k])) * 1000); });
      res[f] = +worst.toFixed(3);
    }
    r.corr[nm] = res;
  }
  // picking at 90 neutral, bones only: ray from lateral at the radial head centre must hit the radius
  R.set(90, 0); for (const k in A.layers) A.layers[k].on = k === 'bones'; A.apply(); A.root.updateMatrixWorld(true);
  const rh = new THREE.Vector3(...L.radial_head_centre).applyMatrix4(model('radius')).applyMatrix4(A.center.matrixWorld);
  const ray = new THREE.Raycaster(rh.clone().add(new THREE.Vector3(-0.2, 0, 0)), new THREE.Vector3(1, 0, 0));
  let h = app.picker.pick(ray); r.pick_lateral = h && h.struct.name; r.pick_ms_bones = +app.picker.ms.toFixed(1);
  A.showAll(); R.set(90, 1); h = app.picker.pick(ray); r.pick_all = h && h.struct.name; r.pick_ms_all = +app.picker.ms.toFixed(1);
  h = app.picker.pick(ray); r.pick_ms_again = +app.picker.ms.toFixed(1);
  // cutting plane: sagittal through the joint, lateral half kept -> the ray from lateral reaches deeper
  A.setClip('sagittal'); A.clip.pos = 0.5; A.clip.flip = false; A.updateClip(); h = app.picker.pick(ray);
  r.pick_clip = h && h.struct.name; A.setClip('off');
  // menu: press the "90° supination" preset like a user would, wait for the animation
  app.menus.tab = 'move'; app.menus.refresh();
  const btn = app.menus.menu.items.find((it) => it.label === '90° supination'); btn.onClick(); await wait(1500);
  r.preset_sup = [+R.flex.toFixed(2), +R.rot.toFixed(2)];
  const sl = app.menus.menu.items.filter((it) => it.t === 'sld'); sl[0].onChange(0.5); r.slider_flex = +R.flex.toFixed(1);
  // simulated VR (no headset here): a fake right controller 30 cm lateral of the radial head, pointing at it
  {
    const X = app.xr, ctrl = new THREE.Object3D(); A.showAll(); R.set(90, 0); A.root.updateMatrixWorld(true);
    const rh2 = new THREE.Vector3(...L.radial_head_centre).applyMatrix4(model('radius')).applyMatrix4(A.center.matrixWorld);
    ctrl.position.copy(rh2).add(new THREE.Vector3(-0.3, 0, 0)); ctrl.lookAt(rh2.clone().add(new THREE.Vector3(-0.6, 0, 0)));
    ctrl.updateMatrixWorld(true);   // lookAt on a non-camera points +z at the target, so -z (the XR ray) points at the elbow
    const h = { ctrl, grip: ctrl, hand: 'right', source: { gamepad: { axes: [0, 0, 0, 0] } } };
    X.hands.right = h; X.mode = 'immersive-vr'; X.needPlace = false; X.n = 0;
    for (let i = 0; i < 12; i++) X.update(1 / 72);
    r.xr_label = app.label.sprite.visible ? app.label.text : null;
    X.trigger(h, true); X.trigger(h, false); r.xr_select = A.selected && A.selected.name;
    const p0 = A.root.position.clone(); X.grabbing.add(h); X.grab = null; X.update(1 / 72);
    ctrl.position.y += 0.1; ctrl.updateMatrixWorld(true); X.update(1 / 72);
    r.xr_grab_mm = +((A.root.position.y - p0.y) * 1000).toFixed(2);
    X.grabbing.clear(); X.grab = null; X.mode = null; X.hands = {}; app.label.show(''); A.select(null);
  }
  // forearm grab (simulated controller through the real XR event handlers), right then left (mirrored) elbow:
  // the same anatomical hand motion must give the same flexion / rotation on both sides
  const c0 = app.renderer.xr.getController(0), g0 = app.renderer.xr.getControllerGrip(0), X = app.xr, F = app.forearm;
  const pulses = [], src = { handedness: 'right', gamepad: { axes: [0, 0, 0, 0], hapticActuators: [{ pulse: (v) => pulses.push(v) }] } };
  c0.dispatchEvent({ type: 'connected', data: src }); X.mode = 'immersive-vr'; X.needPlace = false;
  const about = (axis, pt, deg) => new THREE.Matrix4().makeTranslation(pt.x, pt.y, pt.z).multiply(new THREE.Matrix4()
    .makeRotationAxis(axis, deg * Math.PI / 180)).multiply(new THREE.Matrix4().makeTranslation(-pt.x, -pt.y, -pt.z));
  const put = (Mmodel, q) => {   // hand at model point / with world orientation q
    A.root.updateMatrixWorld(true); const w = new THREE.Vector3().applyMatrix4(Mmodel).applyMatrix4(A.center.matrixWorld);
    for (const o of [c0, g0]) { o.matrix.compose(w, q, new THREE.Vector3(1, 1, 1)); o.matrix.decompose(o.position, o.quaternion, o.scale); o.updateMatrixWorld(true); }   // XR spaces use .matrix
  };
  const worldRot = (axisModel, deg) => {   // a model-frame rotation seen in the world (mirror-safe)
    const L = A.center.matrixWorld.clone().setPosition(0, 0, 0);
    return new THREE.Quaternion().setFromRotationMatrix(L.clone().multiply(new THREE.Matrix4().makeRotationAxis(axisModel, deg * Math.PI / 180))
      .multiply(L.clone().invert()));
  };
  const step = () => X.update(1 / 72), round = (v) => +v.toFixed(2);
  r.grab = {}; app.resetView();
  for (const left of [false, true]) {
    app.setSide(left); R.set(90, 0); F.mode = 'both'; pulses.length = 0;
    const o = {}, Mu = R.poseMatrices(90, 0).ulna;
    let hand = new THREE.Matrix4().makeTranslation(...R.rp.clone().addScaledVector(R.ra, 0.06).applyMatrix4(Mu).toArray());
    const q = new THREE.Quaternion(); put(hand, q);
    c0.dispatchEvent({ type: 'squeezestart' }); o.held = !!F.g && !X.grabbing.size;
    for (let i = 0; i < 20; i++) { hand = about(R.fa, R.fp, -1).multiply(hand); put(hand, q); step(); }   // arc, hand not turned
    o.arc = [round(R.flex), round(R.rot)];
    const axNow = R.ra.clone().transformDirection(R.poseMatrices(R.flex, R.rot).ulna);
    for (let i = 0; i < 30; i++) { q.premultiply(worldRot(axNow, 1)); put(hand, q); step(); }   // supinate 30
    o.twist = [round(R.flex), round(R.rot)];
    for (let i = 0; i < 80; i++) { q.premultiply(worldRot(axNow, 1)); put(hand, q); step(); }   // past full supination
    o.limit = [round(R.rot), pulses.some((v) => v > 0.5)];
    for (let i = 0; i < 10; i++) { q.premultiply(worldRot(axNow, -1)); put(hand, q); step(); }
    o.back = round(R.rot);
    o.label = F.label.sprite.visible ? F.label.text : null;
    c0.dispatchEvent({ type: 'squeezeend' }); o.released = !F.g;
    F.mode = 'flex'; R.set(90, 0); c0.dispatchEvent({ type: 'squeezestart' });
    for (let i = 0; i < 20; i++) { q.premultiply(worldRot(axNow, 1)); put(hand, q); step(); }
    o.flexOnly = round(R.rot); c0.dispatchEvent({ type: 'squeezeend' }); F.mode = 'both';
    // hand on the humerus shaft (6 cm above the joint): the grip moves the model, not the forearm
    put(new THREE.Matrix4().makeTranslation(...R.fp.clone().addScaledVector(new THREE.Vector3(...app.rig.data.shafts.humerus_up), 0.06).toArray()), q);
    c0.dispatchEvent({ type: 'squeezestart' }); o.humerusMovesModel = !F.g && X.grabbing.size === 1;
    c0.dispatchEvent({ type: 'squeezeend' }); X.grab = null;
    r.grab[left ? 'left' : 'right'] = o;
  }
  // mirror: every mesh drawn mirrored (three.js flips the winding), radial head at -x, picking from +x
  R.set(90, 0); A.root.updateMatrixWorld(true);
  let detOK = true; for (const s of A.structs) for (const m of s.meshes) detOK = detOK && m.matrixWorld.determinant() < 0;
  const rhL = new THREE.Vector3(...L.radial_head_centre).applyMatrix4(model('radius')).applyMatrix4(A.center.matrixWorld);
  for (const k in A.layers) A.layers[k].on = k === 'bones'; A.apply();
  h = app.picker.pick(new THREE.Raycaster(rhL.clone().add(new THREE.Vector3(0.2, 0, 0)), new THREE.Vector3(-1, 0, 0)));
  A.showAll(); app.setSide(false); A.root.updateMatrixWorld(true);
  r.mirror = { detOK, x_mm: round((rhL.x + rh2x()) * 1000), pick: h && h.struct.name, title: document.title };
  function rh2x() { return new THREE.Vector3(...L.radial_head_centre).applyMatrix4(model('radius')).applyMatrix4(A.center.matrixWorld).x; }
  // passthrough room + bottom row of the menu in the headset; no overlapping buttons on any tab
  X.mode = 'immersive-ar'; X.setRoom('dim'); r.room = [X.backdrop.visible]; X.setRoom('clear'); r.room.push(X.backdrop.visible);
  app.menus.refresh(); r.arRow = app.menus.menu.items.filter((it) => it.y === 828).map((it) => it.label);
  X.mode = 'immersive-vr'; X.arOK = true; app.menus.refresh(); r.vrRow = app.menus.menu.items.filter((it) => it.y === 828).map((it) => it.label);
  r.overlaps = [];
  for (const tab of ['move', 'layers', 'search', 'tools']) {
    app.menus.tab = tab; app.menus.refresh(); const it = app.menus.menu.items.filter((x) => x.t !== 'txt');
    for (const a of it) { if (a.y + a.h > 900 || a.x + a.w > 640) r.overlaps.push(tab + ': ' + a.label + ' outside');
      for (const b of it) if (a !== b && a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h) r.overlaps.push(tab + ': ' + a.label); }
  }
  X.mode = null; X.hands = {}; app.menus.tab = 'move'; app.menus.refresh(); F.label.show(''); app.label.show(''); A.select(null);
  // something is drawn: non-background pixels
  R.set(90, 0); app.resetView(); await wait(300);
  const gl = app.renderer.getContext(), w = gl.drawingBufferWidth, hh = gl.drawingBufferHeight;
  app.renderer.render(app.scene, app.camera);
  const px = new Uint8Array(w * hh * 4); gl.readPixels(0, 0, w, hh, gl.RGBA, gl.UNSIGNED_BYTE, px);
  let n = 0; for (let i = 0; i < px.length; i += 4) if (Math.abs(px[i] - 0x20) + Math.abs(px[i + 1] - 0x24) + Math.abs(px[i + 2] - 0x2b) > 30) n++;
  r.drawn_pct = +(100 * n / (w * hh)).toFixed(1); r.draw_calls = app.renderer.info.render.calls;
  return r;
}, { expect, L, MARKS, corrExpect });

// desktop: drag the forearm with the mouse (Move tab open): drag = flexion, Shift + drag = rotation, click = select
const spot = () => p.evaluate(async () => {
  const THREE = await import('three'), A = app.anatomy, R = app.rig; A.root.updateMatrixWorld(true);
  const w = R.rp.clone().addScaledVector(R.ra, 0.09).applyMatrix4(R.poseMatrices(R.flex, R.rot).ulna).applyMatrix4(A.center.matrixWorld).project(app.camera);
  return [(w.x + 1) / 2 * innerWidth, (1 - w.y) / 2 * innerHeight];
});
await p.evaluate(() => { app.rig.set(90, 0); app.resetView(); app.anatomy.showAll(); app.menus.tab = 'move'; app.menus.refresh();
  for (const id of ['menuCanvas', 'infoCanvas']) document.getElementById(id).style.pointerEvents = 'none'; });   // menu stays on screen
const pose = () => p.evaluate(() => [app.rig.flex, app.rig.rot]);
const drag = async ([x, y], dx, dy) => { await p.mouse.move(x, y); await p.mouse.down();
  for (let i = 1; i <= 10; i++) await p.mouse.move(x + dx * i / 10, y + dy * i / 10); await p.mouse.up(); };
let [x0, y0] = await pose(); await drag(await spot(), 0, 60); let [x1, y1] = await pose();
res.desk = { flex: +(x1 - x0).toFixed(1), flexRot: +(y1 - y0).toFixed(2) };
await p.keyboard.down('Shift'); await drag(await spot(), 100, 0); await p.keyboard.up('Shift'); [x0, y0] = await pose();
Object.assign(res.desk, { rot: +(y0 - y1).toFixed(1), rotFlex: +(x0 - x1).toFixed(2) });
const sp = await spot(); await p.mouse.click(sp[0], sp[1]);
Object.assign(res.desk, await p.evaluate(async ([x, y]) => {
  const THREE = await import('three'), ray = new THREE.Raycaster(); ray.setFromCamera(new THREE.Vector2(x / innerWidth * 2 - 1, -y / innerHeight * 2 + 1), app.camera);
  const h = app.picker.pick(ray); return { click: app.anatomy.selected && app.anatomy.selected.name, struct: h && h.struct.name };
}, sp));
await b.close(); srv.kill();

const ok = (c) => (c ? 'PASS' : 'FAIL');
console.log(`load ${loadS.toFixed(1)} s · ${res.structures} structures · ${Math.round(res.tris)} triangles · draw calls ${res.draw_calls}`);
console.log('layers', JSON.stringify(res.layers));
for (const [k, v] of Object.entries(res.poses)) console.log(ok(v.landmark_mm < 0.01 && v.skin_mm < 0.05 && v.sphere_out_mm <= 0), 'pose', k, JSON.stringify(v));
for (const [k, v] of Object.entries(res.corr)) if (k !== 'morphMeshes') console.log(ok(v.rest_match_mm < 0.15 &&
  v['90'] < 0.15 && v['102'] < 0.15 && v['140'] < 0.15), 'fix B corrective shapes,', k, '(max mm vs Python at 90 / 102 / 140 deg):',
  JSON.stringify(v), '· meshes with shapes', res.corr.morphMeshes);
console.log(ok(res.pick_lateral === 'Radius'), 'pick (bones only, from lateral at radial head):', res.pick_lateral, res.pick_ms_bones + ' ms');
console.log('INFO pick all layers:', res.pick_all, res.pick_ms_all + ' ms (after pose change), again', res.pick_ms_again + ' ms; with lateral half cut away:', res.pick_clip);
console.log(ok(res.preset_sup[0] === 90 && res.preset_sup[1] === 85), 'preset button 90° supination ->', res.preset_sup.join(' / '));
console.log(ok(Math.abs(res.slider_flex - 70) < 0.1), 'flexion slider at half ->', res.slider_flex);
console.log(ok(!!res.xr_label && res.xr_label === res.xr_select), 'VR (simulated controller): name on pointing', res.xr_label, '/ trigger selects', res.xr_select);
console.log(ok(Math.abs(res.xr_grab_mm - 100) < 0.5), 'VR grip moves the model with the hand:', res.xr_grab_mm, 'mm (hand moved 100)');
for (const [side, o] of Object.entries(res.grab)) {
  console.log(ok(o.held && o.released), side, 'VR: grip on the forearm holds it (not the model), release lets go');
  console.log(ok(Math.abs(o.arc[0] - 70) < 0.5 && Math.abs(o.arc[1]) < 1), side, 'hand arc -20° round the flexion axis -> flexion / rotation', o.arc.join(' / '), '(70 / 0)');
  console.log(ok(Math.abs(o.twist[0] - 70) < 0.5 && Math.abs(o.twist[1] - 30) < 0.5), side, 'hand turned +30° about the forearm ->', o.twist.join(' / '), '(70 / +30)');
  console.log(ok(o.limit[0] === 85 && o.limit[1] && Math.abs(o.back - 75) < 0.5), side, 'past full supination stops at', o.limit[0], '+ haptic; 10° back ->', o.back);
  console.log(ok(Math.abs(o.flexOnly) < 0.01), side, '"Flex only": turning the hand leaves rotation at', o.flexOnly);
  console.log(ok(o.humerusMovesModel), side, 'grip on the humerus moves the model;', 'label:', o.label);
}
const m = res.mirror;
console.log(ok(m.detOK && Math.abs(m.x_mm) < 0.001 && m.pick === 'Radius'), 'left elbow = mirror: all meshes mirrored', m.detOK,
  '· radial head x(left)+x(right)', m.x_mm, 'mm · pick from lateral (+x):', m.pick);
console.log(ok(res.desk && Math.abs(res.desk.flex) > 5 && Math.abs(res.desk.flexRot) < 0.01 && Math.abs(res.desk.rot) > 10 &&
  Math.abs(res.desk.rotFlex) < 0.01 && res.desk.click === res.desk.struct), 'desktop drag on the forearm:', JSON.stringify(res.desk));
console.log(ok(res.room[0] && !res.room[1]), 'passthrough room dimmed / clear:', res.room.join(' / '), '· MR row:', res.arRow.join(', '), '· VR row:', res.vrRow.join(', '));
console.log(ok(!res.overlaps.length), 'menu buttons inside the panel and not overlapping', res.overlaps.slice(0, 4).join('; '));
console.log(ok(res.drawn_pct > 5), 'pixels drawn', res.drawn_pct + '%');
console.log(ok(!errs.length), 'console errors/warnings:', errs.length); errs.slice(0, 8).forEach((e) => console.log('  ' + e));
