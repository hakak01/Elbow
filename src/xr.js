// WebXR (Quest 3): Enter VR / MR, controllers, wrist menu on the left controller, right-hand pointer
// (names on pointing, trigger = select / use the menu), grip = move/turn the model, both grips = scale;
// grip ON the forearm = move the elbow (forearm.js). Passthrough (MR): room clear or dimmed, and a switch
// between full VR and passthrough inside the headset. Adapted from Shoul3er-vr js/xr.js.
import * as THREE from 'three';
import { XRControllerModelFactory } from 'three/addons/webxr/XRControllerModelFactory.js';

const MIN_S = 0.5, MAX_S = 12;

export class XR {
  constructor(app) {
    this.app = app; const r = app.renderer;
    this.hands = {}; this.grabbing = new Set(); this.grab = null; this.mode = null; this.n = 0;
    this.ray = new THREE.Raycaster();
    r.xr.enabled = true; r.xr.setReferenceSpaceType('local-floor');
    const factory = new XRControllerModelFactory();
    for (let i = 0; i < 2; i++) {
      const ctrl = r.xr.getController(i), grip = r.xr.getControllerGrip(i);
      grip.add(factory.createControllerModel(grip));
      app.scene.add(ctrl, grip);
      const h = { ctrl, grip, hand: null, source: null };
      ctrl.addEventListener('connected', (e) => this.connect(h, e.data));
      ctrl.addEventListener('disconnected', () => { this.app.forearm.squeeze(h, false); h.hand = null; h.source = null; });
      ctrl.addEventListener('selectstart', () => this.trigger(h, true));
      ctrl.addEventListener('selectend', () => this.trigger(h, false));
      ctrl.addEventListener('squeezestart', () => { if (!this.app.forearm.squeeze(h, true)) { this.grabbing.add(h); this.grab = null; } });
      ctrl.addEventListener('squeezeend', () => { if (!this.app.forearm.squeeze(h, false)) { this.grabbing.delete(h); this.grab = null; } });
    }
    // pointer line + cursor for the right hand
    this.line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3(0, 0, -1)]),
      new THREE.LineBasicMaterial({ color: 0xffffff }));
    this.cursor = new THREE.Mesh(new THREE.SphereGeometry(0.004), new THREE.MeshBasicMaterial({ color: 0xffc233 }));
    app.scene.add(this.cursor); this.cursor.visible = false;
    // wrist menu (on the left controller once it is known)
    this.wrist = new THREE.Group();
    this.wrist.position.set(0.14, 0.03, 0.0); this.wrist.rotation.x = -0.6;
    this.wrist.add(app.menus.menu.mesh);
    app.menus.info.mesh.position.set(0, 0.14 + 0.065, 0); this.wrist.add(app.menus.info.mesh);
    this.panels = [app.menus.menu, app.menus.info];
    this.lastDir = new THREE.Vector3(); this.prevDir = new THREE.Vector3(); this.lastV = -1;
    // passthrough: 'clear' = room as it is; 'dim' = a dark see-through sphere round the user (model stands out,
    // room still visible). three.js clears to transparent in passthrough, so a background colour would not work.
    this.room = 'clear';
    this.backdrop = new THREE.Mesh(new THREE.SphereGeometry(30, 32, 16), new THREE.MeshBasicMaterial({ color: 0x0b0e12,
      side: THREE.BackSide, transparent: true, opacity: 0.8, depthWrite: false, toneMapped: false }));
    this.backdrop.renderOrder = -10; this.backdrop.visible = false; app.scene.add(this.backdrop);
    this.setupButtons();
  }

  async setupButtons() {
    const vr = document.getElementById('vrBtn'), ar = document.getElementById('arBtn');
    if (!navigator.xr) { vr.textContent = 'VR not available'; ar.style.display = 'none'; return; }
    if (await navigator.xr.isSessionSupported('immersive-vr').catch(() => false)) {
      vr.disabled = false; vr.onclick = () => this.start('immersive-vr');
    } else vr.textContent = 'VR not available';
    if (await navigator.xr.isSessionSupported('immersive-ar').catch(() => false)) {
      this.arOK = true; ar.disabled = false; ar.onclick = () => this.start('immersive-ar');
    } else ar.style.display = 'none';
  }

  async start(type) {
    const s = await navigator.xr.requestSession(type, { optionalFeatures: ['local-floor', 'bounded-floor'] });
    this.mode = type; const app = this.app;
    app.scene.background = type === 'immersive-ar' ? null : app.bg;
    app.renderer.xr.setFoveation(1);
    await app.renderer.xr.setSession(s);
    this.needPlace = true; this.setRoom(this.room);
    s.addEventListener('end', () => {
      this.mode = null; app.scene.background = app.bg; this.backdrop.visible = false; app.forearm.end();
      app.onXREnd(); app.menus.refresh();
      const next = this.next; this.next = null;
      if (next) setTimeout(() => this.start(next).catch(() => this.askClick(next)), 50);
    });
    app.menus.refresh();
  }
  end() { const s = this.app.renderer.xr.getSession(); if (s) s.end(); }
  setRoom(room) { this.room = room; this.backdrop.visible = this.mode === 'immersive-ar' && room === 'dim'; }
  // full VR <-> passthrough from inside the headset: end this session, start the other. If the browser wants
  // a fresh click for the new session, the page button for it lights up instead.
  switchTo(type) { const s = this.app.renderer.xr.getSession(); if (!s) return; this.next = type; s.end(); }
  askClick(type) {
    const b = document.getElementById(type === 'immersive-ar' ? 'arBtn' : 'vrBtn');
    b.textContent = '▶ Tap: ' + (type === 'immersive-ar' ? 'Enter Passthrough (MR)' : 'Enter VR'); b.style.outline = '3px solid #ffd54a';
  }

  connect(h, source) {
    h.source = source; h.hand = source.handedness; this.hands[h.hand] = h;
    if (h.hand === 'left') h.grip.add(this.wrist);
    if (h.hand === 'right') h.ctrl.add(this.line);
  }

  // Place the elbow (life size) 45 cm in front of the head, 25 cm below eye level, anterior side towards the user.
  place() {
    const cam = this.app.renderer.xr.getCamera(), head = new THREE.Vector3(), q = new THREE.Quaternion();
    cam.getWorldPosition(head); cam.getWorldQuaternion(q);
    if (head.lengthSq() < 1e-4) return false;            // headset pose not known yet
    const f = new THREE.Vector3(0, 0, -1).applyQuaternion(q); f.y = 0;
    if (f.lengthSq() < 1e-6) f.set(0, 0, -1); f.normalize();
    const root = this.app.root;
    root.scale.setScalar(1);
    root.position.copy(head).addScaledVector(f, 0.45).add(new THREE.Vector3(0, -0.25, 0));
    root.quaternion.setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.atan2(-f.x, -f.z));
    return true;
  }

  // Focus: bring a structure 35 cm in front of the head; enlarge small ones.
  focus(s) {
    const root = this.app.root, cam = this.app.renderer.xr.getCamera();
    root.updateMatrixWorld(true);
    const { center, size } = this.app.picker.bounds(s);
    const local = root.worldToLocal(center.clone());
    const sc = THREE.MathUtils.clamp(root.scale.x * Math.max(1, 0.12 / Math.max(size, 1e-4)), MIN_S, MAX_S);
    root.scale.setScalar(sc);
    const head = new THREE.Vector3(), q = new THREE.Quaternion();
    cam.getWorldPosition(head); cam.getWorldQuaternion(q);
    const target = head.addScaledVector(new THREE.Vector3(0, 0, -1).applyQuaternion(q), 0.35);
    root.position.copy(target).sub(local.multiplyScalar(sc).applyQuaternion(root.quaternion));
  }

  panelHit() {
    const hits = this.ray.intersectObjects(this.panels.map((p) => p.mesh), false);
    return hits[0] || null;
  }

  trigger(h, down) {
    if (h.hand !== 'right') return;
    this.ray.setFromXRController(h.ctrl);
    if (!down) { this.panels.forEach((p) => p.up()); return; }
    const ph = this.panelHit();
    if (ph) { const p = ph.object.userData.panel; p.down(...p.uvToPx(ph.uv)); return; }
    const hit = this.app.picker.pick(this.ray);
    this.app.anatomy.select(hit ? hit.struct : null);
    this.app.menus.refresh();
  }

  update(dt) {
    if (!this.mode) return;
    if (this.needPlace && this.place()) this.needPlace = false;
    const R = this.hands.right, app = this.app; this.n++;
    if (R && R.source) {
      this.ray.setFromXRController(R.ctrl);
      const ph = this.panelHit();
      this.panels.forEach((p) => { if (!ph || ph.object !== p.mesh) p.leave(); });
      if (ph) {
        const p = ph.object.userData.panel; p.move(...p.uvToPx(ph.uv));
        this.cursor.position.copy(ph.point); this.cursor.visible = true;
        this.line.scale.z = ph.distance; app.label.show('');
      } else { this.cursor.visible = false; this.line.scale.z = 1.5; this.hover(); }
      // thumbstick moves the cutting plane
      const gp = R.source.gamepad, A = app.anatomy;
      if (gp && gp.axes.length >= 4 && A.clip.mode !== 'off' && Math.abs(gp.axes[3]) > 0.15) {
        A.clip.pos = THREE.MathUtils.clamp(A.clip.pos - gp.axes[3] * dt * 0.25, 0, 1);
        this.stickMoved = true;
      } else if (this.stickMoved) { this.stickMoved = false; app.menus.refresh(); }
    }
    this.updateGrab();
    app.forearm.update();
  }

  // names on pointing: every 4th frame, once the pointer moves slowly (< ~10 deg/s), re-pick if the ray
  // turned, the model moved or the pose changed (picking costs a few ms, so not while sweeping)
  hover() {
    const app = this.app, L = app.label;
    if (!app.hover.on || this.grabbing.size || app.forearm.g || app.menus.menu.drag) { L.show(''); return; }
    if (this.n % 4) return;
    const fast = this.ray.ray.direction.angleTo(this.prevDir) > 0.01; this.prevDir.copy(this.ray.ray.direction);
    if (fast) { L.show(''); this.lastV = -1; return; }
    const r = app.root, d = this.ray.ray.direction,
      v = [app.picker.version, ...r.position.toArray(), ...r.quaternion.toArray(), r.scale.x].map((x) => x.toFixed(4)).join();
    if (d.angleTo(this.lastDir) < 0.003 && v === this.lastV) return;
    this.lastDir.copy(d); this.lastV = v;
    const hit = app.picker.pick(this.ray);
    const eye = app.renderer.xr.getCamera().getWorldPosition(new THREE.Vector3());
    if (hit) { L.show(hit.struct.name, hit.point, eye); this.line.scale.z = hit.distance; } else L.show('');
  }

  updateGrab() {
    const root = this.app.root, hs = [...this.grabbing];
    if (!hs.length) return;
    if (!this.grab) {   // (re)start a grab
      const g = { n: hs.length, pos: root.position.clone(), quat: root.quaternion.clone(), scale: root.scale.x };
      if (hs.length === 1) {
        g.inv = hs[0].ctrl.matrixWorld.clone().invert();
        g.model = root.matrixWorld.clone();
      } else {
        const a = hs[0].ctrl.getWorldPosition(new THREE.Vector3()), b = hs[1].ctrl.getWorldPosition(new THREE.Vector3());
        g.mid = a.clone().add(b).multiplyScalar(0.5); g.dist = a.distanceTo(b); g.dir = b.clone().sub(a).normalize();
      }
      this.grab = g; return;
    }
    const g = this.grab;
    if (g.n === 1) {
      const m = new THREE.Matrix4().multiplyMatrices(hs[0].ctrl.matrixWorld, g.inv).multiply(g.model);
      const s = new THREE.Vector3(); m.decompose(root.position, root.quaternion, s);
    } else {
      const a = hs[0].ctrl.getWorldPosition(new THREE.Vector3()), b = hs[1].ctrl.getWorldPosition(new THREE.Vector3());
      const mid = a.clone().add(b).multiplyScalar(0.5), dir = b.clone().sub(a).normalize();
      const sc = THREE.MathUtils.clamp(g.scale * a.distanceTo(b) / Math.max(g.dist, 1e-3), MIN_S, MAX_S);
      const q = new THREE.Quaternion().setFromUnitVectors(g.dir, dir);
      root.scale.setScalar(sc);
      root.quaternion.copy(q).multiply(g.quat);
      root.position.copy(g.pos).sub(g.mid).multiplyScalar(sc / g.scale).applyQuaternion(q).add(mid);
    }
  }
}
