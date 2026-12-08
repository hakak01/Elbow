// Hold the forearm to move the elbow (owner request after Session 5).
// VR: squeeze the grip with a controller ON the forearm (or, with the Move tab open, while the right hand points at
//   a structure that moves with the forearm). The forearm then follows the hand, like a patient's forearm held:
//   - the hand moving round the flexion axis = flexion / extension (angle of the hand about the axis);
//   - the hand turning about the forearm's long axis = pronation / supination. Hand turns are measured in the
//     ulna's frame and split into a flexion-axis part (dropped) and a rotation-axis part, so flexing never adds
//     rotation by itself. At the end of a range the forearm stops and the grip "slips" (no lag coming back).
//   Haptic tick at the start of a grab and at the end of a range. The other hand's grip still moves the model.
// Desktop / phone (Move tab on screen): drag a forearm structure = flexion; Shift + drag = pronation / supination;
// a click still selects.
// All maths in the model frame (data/rig.json), so the mirrored left elbow behaves the same way.
import * as THREE from 'three';
import { HoverLabel } from './pick.js';

const R2D = 180 / Math.PI;
const SOFT = 0.02;       // m (model): soft tissue over the forearm bones that still counts as "on the forearm"
const REACH = 0.03;      // m (world): controller size
const MIN_ARM = 0.025;   // m (model): a held point must be this far from the flexion axis
const DESK_DEG_PX = 0.5; // desktop pronation / supination, degrees per pixel
export const GRAB_MODES = [['off', 'Off'], ['both', 'Flex + rotate'], ['flex', 'Flex only'], ['rot', 'Rotate only']];

const share = (s) => { const w = (s && s.moves_with) || {}; return (w.ulna || 0) + (w.radius || 0); };
const signed = (a, b, k) => Math.atan2(k.dot(new THREE.Vector3().crossVectors(a, b)), a.dot(b));
function minDist(P, p) {   // nearest of the points P (flat xyz) to p, metres
  let best = Infinity;
  for (let i = 0; i < P.length; i += 3) {
    const dx = P[i] - p.x, dy = P[i + 1] - p.y, dz = P[i + 2] - p.z, d = dx * dx + dy * dy + dz * dz;
    if (d < best) best = d;
  }
  return Math.sqrt(best);
}

export class ForearmGrab {
  constructor(app) {
    this.app = app; this.mode = 'both'; this.g = null; this.n = 0;
    this.label = new HoverLabel(app.scene); this.ray = new THREE.Raycaster();
    const R = app.rig; this.ok = !!(R && R.ok);
    this.c = this.ok ? R.fa.dot(R.ra) : 0;   // flexion and rotation axes are not quite perpendicular
    this.pts = {};                           // ~1500 rest-pose surface points per bone, model frame
    for (const [name, key] of [['Humerus', 'humerus'], ['Ulna', 'ulna'], ['Radius', 'radius']]) {
      const s = app.anatomy.structs.find((x) => x.name === name), out = [], v = new THREE.Vector3();
      if (s) for (const m of s.meshes) {
        const pos = m.geometry.attributes.position, step = Math.max(1, Math.floor(pos.count / 1500));
        for (let i = 0; i < pos.count; i += step) out.push(...v.fromBufferAttribute(pos, i).applyMatrix4(m.bindMatrix).toArray());
      }
      this.pts[key] = new Float32Array(out);
    }
    this.attachDom();
  }

  toModel() { const C = this.app.anatomy.center; C.updateWorldMatrix(true, false); return C.matrixWorld.clone().invert(); }
  pose() { const R = this.app.rig; return R.poseMatrices(R.flex, R.rot); }
  armVec(p) {   // model point -> its offset from the flexion axis, perpendicular to the axis
    const R = this.app.rig, v = p.clone().sub(R.fp); return v.addScaledVector(R.fa, -v.dot(R.fa));
  }
  eye() { const a = this.app; return (a.inXR() ? a.renderer.xr.getCamera() : a.camera).getWorldPosition(new THREE.Vector3()); }

  // Does this world point count as holding the forearm? (nearer the ulna/radius than the humerus, within reach)
  near(world) {
    const C = this.app.anatomy.center; C.updateWorldMatrix(true, false);
    const sc = Math.cbrt(Math.abs(C.matrixWorld.determinant())), p = world.clone().applyMatrix4(this.toModel()), P = this.pose();
    const d = (key, M) => minDist(this.pts[key], M ? p.clone().applyMatrix4(M.clone().invert()) : p);
    const df = Math.min(d('ulna', P.ulna), d('radius', P.radius));
    return df < SOFT + REACH / sc && df < d('humerus') && this.armVec(p).length() > MIN_ARM;
  }

  // ---- grab ------------------------------------------------------------------------------------------------
  begin(src, kind, dist) {
    const R = this.app.rig; R.anim = null;
    this.g = { src, kind, dist, f: R.flex, r: R.rot, lim: false };
    this.g.lastV = this.armVec(this.handle());
    if (kind !== 'desk') this.g.lastB = this.basis();
    this.pulse(0.25, 25);
  }
  end() { if (!this.g) return false; this.g = null; this.label.show(''); if (this.app.menus) this.app.menus.refresh(); return true; }

  // the held point, model frame: the hand (near), a point riding on the pointer ray (ray, desktop)
  handle() {
    const g = this.g, w = new THREE.Vector3();
    if (g.kind === 'near') g.src.grip.getWorldPosition(w);
    else {
      if (g.kind === 'ray') { g.src.ctrl.updateWorldMatrix(true, false); this.ray.setFromXRController(g.src.ctrl); }
      this.ray.ray.at(g.dist, w);
    }
    return w.applyMatrix4(this.toModel());
  }
  // controller orientation in the ulna's frame (rest pose coordinates), as a rotation matrix
  basis() {
    const o = this.g.src.ctrl; o.updateWorldMatrix(true, false);
    const T = this.toModel(), Ui = this.pose().ulna.clone().invert();
    const x = new THREE.Vector3().setFromMatrixColumn(o.matrixWorld, 0).transformDirection(T).transformDirection(Ui);
    const y = new THREE.Vector3().setFromMatrixColumn(o.matrixWorld, 1).transformDirection(T).transformDirection(Ui);
    y.addScaledVector(x, -y.dot(x)).normalize();
    return new THREE.Matrix4().makeBasis(x, y, new THREE.Vector3().crossVectors(x, y));
  }
  // small rotation D (ulna frame) -> its part about the rotation axis, degrees (flexion-axis part removed)
  twist(D) {
    const R = this.app.rig, q = new THREE.Quaternion().setFromRotationMatrix(D);
    if (q.w < 0) q.set(-q.x, -q.y, -q.z, -q.w);
    const s = Math.sqrt(Math.max(0, 1 - q.w * q.w)), ang = 2 * Math.acos(Math.min(1, q.w));
    const w = new THREE.Vector3(q.x, q.y, q.z).multiplyScalar(s > 1e-9 ? ang / s : 2);
    const a = w.dot(R.ra), b = w.dot(R.fa), c = this.c;
    return (a - c * b) / (1 - c * c) * R2D;
  }

  drag(deskRot = 0) {
    const g = this.g, R = this.app.rig, m = this.mode, desk = g.kind === 'desk';
    const doF = m === 'flex' || (m === 'both' && !(desk && g.shift)), doR = m === 'rot' || (m === 'both' && (!desk || g.shift));
    const H = this.handle(), v = this.armVec(H);
    if (v.length() > 0.008) { if (doF && g.lastV.length() > 0.008) g.f += signed(g.lastV, v, R.fa) * R2D; g.lastV = v; }
    if (!desk) { const B = this.basis(); if (doR) g.r += this.twist(B.clone().multiply(g.lastB.clone().transpose())); g.lastB = B; }
    else if (doR) g.r += deskRot;
    const f = THREE.MathUtils.clamp(g.f, ...R.range.flex), r = THREE.MathUtils.clamp(g.r, ...R.range.rot);
    const lim = f !== g.f || r !== g.r;
    if (lim && !g.lim) this.pulse(0.7, 50);
    Object.assign(g, { f, r, lim });
    if (Math.abs(f - R.flex) > 1e-4 || Math.abs(r - R.rot) > 1e-4) R.set(f, r);
    const ro = Math.round(R.rot), t = `Flexion ${Math.round(R.flex)}° · ` +
      (ro === 0 ? 'neutral' : (ro < 0 ? 'pronation ' : 'supination ') + Math.abs(ro) + '°') + (lim ? ' (end of range)' : '');
    this.label.show(t, H.applyMatrix4(this.app.anatomy.center.matrixWorld), this.eye());
  }

  pulse(v, ms) {
    const s = this.g && this.g.src && this.g.src.source, a = s && s.gamepad && s.gamepad.hapticActuators;
    if (a && a[0] && a[0].pulse) try { a[0].pulse(v, ms); } catch (e) { /* no haptics */ }
  }

  // ---- VR (called by xr.js) ---------------------------------------------------------------------------------
  // squeeze start / end of hand h; true = handled here (else the grip moves the model)
  squeeze(h, down) {
    if (!down) return !!(this.g && this.g.src === h) && this.end();
    if (!this.ok || this.mode === 'off') return false;
    if (this.near(h.grip.getWorldPosition(new THREE.Vector3()))) { if (!this.g) this.begin(h, 'near'); return true; }
    if (!this.g && h.hand === 'right' && this.app.menus.tab === 'move') {
      h.ctrl.updateWorldMatrix(true, false); this.ray.setFromXRController(h.ctrl);
      const hit = this.app.picker.pick(this.ray);
      if (hit && share(hit.struct) >= 0.5) { this.begin(h, 'ray', hit.distance); return true; }
    }
    return false;
  }
  update() {
    if (!this.ok) return;
    if (this.g) { if (this.g.kind !== 'desk') this.drag(); return; }
    const X = this.app.xr;   // hint when a free hand is on the forearm
    if (!X || !X.mode || this.mode === 'off' || this.n++ % 6) return;
    let at = null;
    for (const h of Object.values(X.hands)) if (h.source && !X.grabbing.has(h)) {
      const w = h.grip.getWorldPosition(new THREE.Vector3()); if (this.near(w)) { at = w; break; }
    }
    this.label.show(at ? 'Squeeze the grip to move the forearm' : '', at, at && this.eye());
  }

  // ---- desktop / phone: press on a forearm structure while the Move tab is on screen ----------------------------
  // screen direction (pixels, y down) in which the held surface point moves when the forearm supinates
  screenDir(world) {
    const R = this.app.rig, P = this.pose(), C = this.app.anatomy.center.matrixWorld, cam = this.app.camera;
    const p = world.clone().applyMatrix4(this.toModel()), ax = R.ra.clone().transformDirection(P.ulna), pt = R.rp.clone().applyMatrix4(P.ulna);
    const p2 = p.clone().sub(pt).applyAxisAngle(ax, 2 / R2D).add(pt);
    const a = p.applyMatrix4(C).project(cam), b = p2.applyMatrix4(C).project(cam);
    const d = new THREE.Vector2((b.x - a.x) * innerWidth, (a.y - b.y) * innerHeight);
    return d.lengthSq() > 1e-12 ? d.normalize() : new THREE.Vector2(1, 0);
  }
  attachDom() {
    const app = this.app, el = app.renderer.domElement, ndc = new THREE.Vector2();
    const cast = (e) => { ndc.set(e.clientX / innerWidth * 2 - 1, -e.clientY / innerHeight * 2 + 1); this.ray.setFromCamera(ndc, app.camera); };
    const mine = (e) => this.g && this.g.kind === 'desk' && e.pointerId === this.pid;
    addEventListener('pointerdown', (e) => {
      if (e.target !== el || e.button !== 0 || !app.ready || app.inXR() || !this.ok || this.mode === 'off' || this.g ||
        app.menus.tab !== 'move' || document.getElementById('menuCanvas').style.display === 'none') return;
      cast(e); const hit = app.picker.pick(this.ray);
      if (!hit || share(hit.struct) < 0.5) return;
      e.stopImmediatePropagation(); this.pid = e.pointerId; el.setPointerCapture(e.pointerId);
      this.begin(null, 'desk', hit.distance);
      Object.assign(this.g, { shift: e.shiftKey, x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, struct: hit.struct,
        J: this.screenDir(hit.point) });
    }, { capture: true });
    addEventListener('pointermove', (e) => {
      if (!mine(e)) return;
      e.stopImmediatePropagation(); cast(e);
      const g = this.g, dx = e.clientX - g.x, dy = e.clientY - g.y; g.x = e.clientX; g.y = e.clientY;
      this.drag((dx * g.J.x + dy * g.J.y) * DESK_DEG_PX);
    }, { capture: true });
    const up = (e) => {
      if (!mine(e)) return;
      e.stopImmediatePropagation(); const g = this.g; this.end();
      if (Math.hypot(e.clientX - g.x0, e.clientY - g.y0) < 6) { app.anatomy.select(g.struct); app.menus.refresh(); }   // a click
    };
    addEventListener('pointerup', up, { capture: true }); addEventListener('pointercancel', up, { capture: true });
  }
}
