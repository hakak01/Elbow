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

const res = await p.evaluate(async ({ expect, L, MARKS }) => {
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
  // something is drawn: non-background pixels
  R.set(90, 0); app.resetView(); await wait(300);
  const gl = app.renderer.getContext(), w = gl.drawingBufferWidth, hh = gl.drawingBufferHeight;
  app.renderer.render(app.scene, app.camera);
  const px = new Uint8Array(w * hh * 4); gl.readPixels(0, 0, w, hh, gl.RGBA, gl.UNSIGNED_BYTE, px);
  let n = 0; for (let i = 0; i < px.length; i += 4) if (Math.abs(px[i] - 0x20) + Math.abs(px[i + 1] - 0x24) + Math.abs(px[i + 2] - 0x2b) > 30) n++;
  r.drawn_pct = +(100 * n / (w * hh)).toFixed(1); r.draw_calls = app.renderer.info.render.calls;
  return r;
}, { expect, L, MARKS });
await b.close(); srv.kill();

const ok = (c) => (c ? 'PASS' : 'FAIL');
console.log(`load ${loadS.toFixed(1)} s · ${res.structures} structures · ${Math.round(res.tris)} triangles · draw calls ${res.draw_calls}`);
console.log('layers', JSON.stringify(res.layers));
for (const [k, v] of Object.entries(res.poses)) console.log(ok(v.landmark_mm < 0.01 && v.skin_mm < 0.05 && v.sphere_out_mm <= 0), 'pose', k, JSON.stringify(v));
console.log(ok(res.pick_lateral === 'Radius'), 'pick (bones only, from lateral at radial head):', res.pick_lateral, res.pick_ms_bones + ' ms');
console.log('INFO pick all layers:', res.pick_all, res.pick_ms_all + ' ms (after pose change), again', res.pick_ms_again + ' ms; with lateral half cut away:', res.pick_clip);
console.log(ok(res.preset_sup[0] === 90 && res.preset_sup[1] === 85), 'preset button 90° supination ->', res.preset_sup.join(' / '));
console.log(ok(Math.abs(res.slider_flex - 70) < 0.1), 'flexion slider at half ->', res.slider_flex);
console.log(ok(!!res.xr_label && res.xr_label === res.xr_select), 'VR (simulated controller): name on pointing', res.xr_label, '/ trigger selects', res.xr_select);
console.log(ok(Math.abs(res.xr_grab_mm - 100) < 0.5), 'VR grip moves the model with the hand:', res.xr_grab_mm, 'mm (hand moved 100)');
console.log(ok(res.drawn_pct > 5), 'pixels drawn', res.drawn_pct + '%');
console.log(ok(!errs.length), 'console errors/warnings:', errs.length); errs.slice(0, 8).forEach((e) => console.log('  ' + e));
