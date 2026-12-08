// Entry point: renderer, loading (models/*.glb, data/structures.json, data/rig.json), desktop controls,
// names on pointing (mouse), render loop. Adapted from Shoul3er-vr js/main.js.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Anatomy } from './anatomy.js';
import { Menus } from './menu.js';
import { XR } from './xr.js';
import { Rig, prepareSkins } from './rig.js';
import { Picker, HoverLabel } from './pick.js';
import { ForearmGrab } from './forearm.js';

const FILES = ['bones', 'ligaments', 'muscles', 'nerves', 'vessels', 'attachments'];
const app = { fps: 0, hover: { on: true }, bg: new THREE.Color('#20242b') };
window.app = app;

const renderer = new THREE.WebGLRenderer({ canvas: document.getElementById('c3d'), antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.localClippingEnabled = true;
app.renderer = renderer;

const scene = new THREE.Scene(); app.scene = scene; scene.background = app.bg;
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.add(new THREE.HemisphereLight(0xffffff, 0x445566, 0.6));
const sun = new THREE.DirectionalLight(0xffffff, 1.4); sun.position.set(0.5, 1, 1.2); scene.add(sun);
const camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.01, 50);
const controls = new OrbitControls(camera, renderer.domElement);
app.camera = camera; app.controls = controls;
controls.enableDamping = true; controls.minDistance = 0.03; controls.maxDistance = 3;
const root = new THREE.Group(); scene.add(root); app.root = root;
app.label = new HoverLabel(scene);

const fill = document.getElementById('fill'), loadText = document.getElementById('loadText');
const fail = (e) => { loadText.textContent = 'Loading failed: ' + e; console.error(e); };

async function load() {
  const get = (u) => fetch(u, { cache: 'no-cache' }).then((r) => r.ok ? r.json() : null);
  const [info, rigData] = await Promise.all([get('data/structures.json'), get('data/rig.json')]);
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  const got = {}, tot = {}, size = (f) => (info.files[f] && info.files[f].mb || 0.2) * 1e6;
  const bar = () => { const g = FILES.reduce((a, f) => a + (got[f] || 0), 0), t = FILES.reduce((a, f) => a + (tot[f] || size(f)), 0);
    fill.style.width = Math.min(100, 100 * g / t) + '%'; };
  const gltfs = await Promise.all(FILES.map((f) => loader.loadAsync('models/' + f + '.glb',
    (e) => { got[f] = e.loaded; if (e.total) tot[f] = e.total; bar(); })));
  loadText.textContent = 'Preparing…';
  const all = new THREE.Group();
  for (const g of gltfs) for (const n of [...g.scene.children]) all.add(n);
  const skel = prepareSkins(all);
  if (skel && rigData) app.rig = new Rig(skel, rigData);   // before Anatomy moves the models (rest = model frame)
  const A = new Anatomy(root, all, info, rigData ? rigData.flexion.point : [0, 1.1, 0]); app.anatomy = A;
  app.picker = new Picker(A, app.rig);
  app.stats = { tris: 0 }; for (const s of A.structs) for (const m of s.meshes) app.stats.tris += m.geometry.index.count / 3;
  app.menus = new Menus(app);
  A.onChange = () => app.menus && app.menus.buildInfo();
  if (app.rig) app.rig.onPose = () => { app.poseChanged = true; };
  app.menus.menu.attachDom('menuCanvas'); app.menus.info.attachDom('infoCanvas');
  app.xr = new XR(app);
  app.forearm = new ForearmGrab(app);
  resetView();
  renderer.compile(scene, camera);
  document.getElementById('loading').style.display = 'none';
  app.ready = true;
}

function resetView() {
  root.position.set(0, 0, 0); root.quaternion.identity(); root.scale.setScalar(1);
  if (app.xr && app.xr.mode) { app.xr.needPlace = true; return; }
  camera.position.set(app.anatomy && app.anatomy.left ? 0.22 : -0.22, 0.095, 0.42); controls.target.set(0, 0.005, 0); controls.update();   // elbow centre = 0,0,0; anterolateral view
}
function focus(s) {
  if (app.xr && app.xr.mode) return app.xr.focus(s);
  root.updateMatrixWorld(true);
  const { center, size } = app.picker.bounds(s);
  const dir = camera.position.clone().sub(controls.target).normalize();
  controls.target.copy(center);
  camera.position.copy(center).addScaledVector(dir, Math.max(size * 2.2, 0.08));
  controls.update();
}
Object.assign(app, {
  resetView, focus,
  inXR: () => !!(app.xr && app.xr.mode),
  exitXR: () => app.xr && app.xr.end(),
  // right <-> left elbow; on the desktop the camera is mirrored too, so the same side of the elbow stays in view
  setSide: (left) => {
    if (left === app.anatomy.left) return;
    app.anatomy.setSide(left); document.getElementById('sideTag').textContent = left ? 'LEFT elbow' : 'RIGHT elbow';
    if (!app.inXR()) { camera.position.x = -camera.position.x; controls.target.x = -controls.target.x; controls.update(); }
    app.menus.refresh();
  },
  onXREnd: () => { app.xr.cursor.visible = false; app.label.show(''); resetView(); },
});

// menu button (show/hide the on-screen menu)
const menuBtn = document.getElementById('menuBtn');
menuBtn.onclick = () => { const c = document.getElementById('menuCanvas'); c.style.display = c.style.display === 'none' ? '' : 'none'; };
if (innerWidth < 700) setTimeout(() => menuBtn.onclick(), 0);   // phones start with the menu closed
addEventListener('keydown', (e) => app.menus && app.menus.key(e));

// mouse: click / tap selects (drags are ignored); pointing shows the name in a tooltip
const ray = new THREE.Raycaster(), tip = document.getElementById('tip'), mouse = { x: 0, y: 0, moved: false, t: 0 };
let downAt = null;
const rayAt = (x, y) => { ray.setFromCamera(new THREE.Vector2(x / innerWidth * 2 - 1, -y / innerHeight * 2 + 1), camera); return ray; };
renderer.domElement.addEventListener('pointerdown', (e) => { downAt = [e.clientX, e.clientY]; tip.style.display = 'none'; });
renderer.domElement.addEventListener('pointerup', (e) => {
  const d = downAt; downAt = null;
  if (!d || !app.ready || Math.hypot(e.clientX - d[0], e.clientY - d[1]) > 6) return;
  const hit = app.picker.pick(rayAt(e.clientX, e.clientY));
  app.anatomy.select(hit ? hit.struct : null); app.menus.refresh();
});
renderer.domElement.addEventListener('pointermove', (e) => { Object.assign(mouse, { x: e.clientX, y: e.clientY, moved: true }); });
renderer.domElement.addEventListener('pointerleave', () => { tip.style.display = 'none'; mouse.moved = false; });
function mouseHover(now) {
  if (!app.ready || app.inXR() || downAt || !app.hover.on || app.forearm.g) { if (!app.hover.on) tip.style.display = 'none'; return; }
  if (!mouse.moved || now - mouse.t < 80) return;
  mouse.moved = false; mouse.t = now;
  const hit = app.picker.pick(rayAt(mouse.x, mouse.y));
  if (!hit) { tip.style.display = 'none'; return; }
  tip.textContent = hit.struct.name; tip.style.display = 'block';
  tip.style.left = (mouse.x + 14) + 'px'; tip.style.top = (mouse.y + 10) + 'px';
}
addEventListener('resize', () => {
  if (renderer.xr.isPresenting) return;
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight);
});

const clock = new THREE.Clock(); let frames = 0, tFps = 0;
renderer.setAnimationLoop((now) => {
  const dt = Math.min(clock.getDelta(), 0.1);
  frames++; tFps += dt;
  if (tFps >= 1) {
    app.fps = Math.round(frames / tFps); frames = 0; tFps = 0;
    if (app.menus && app.menus.tab === 'tools') app.menus.refresh();
  }
  if (app.rig) app.rig.update(dt);
  if (app.poseChanged && app.menus && !app.menus.menu.drag && frames % 3 === 0) {   // keep the sliders in step
    app.poseChanged = false; if (app.menus.tab === 'move') app.menus.buildMenu();
  }
  if (app.xr) app.xr.update(dt);
  if (!app.inXR()) controls.update();
  if (app.anatomy) { root.updateMatrixWorld(); app.anatomy.updateClip(); }
  mouseHover(now);
  renderer.render(scene, camera);
});

load().catch(fail);
