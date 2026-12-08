// Picking skinned meshes quickly, on the CPU (no extra library):
// - each mesh keeps its posed (skinned) vertex positions, recomputed only after the pose changed and only when
//   a ray passes near it (conservative posed bounding sphere: rest sphere moved by every bone that drives it);
// - candidates are tested nearest-sphere first with a tight triangle loop, stopping once a solid hit is nearer
//   than the next sphere. Hits on the cut-away side of the cutting plane are ignored.
// Also the hover name label used in VR (a sprite that keeps the same size on screen).
import * as THREE from 'three';

const _m = new THREE.Matrix4(), _inv = new THREE.Matrix4(), _o = new THREE.Vector3(), _d = new THREE.Vector3();
const PAD = 0.0005;   // m, margin for rounding / skin weights not summing exactly to 1
const _p = new THREE.Vector3(), _plane = new THREE.Plane(), _s = new THREE.Sphere();

export class Picker {
  constructor(A, rig) { this.A = A; this.rig = rig; this.ms = 0; }
  get version() { return this.rig ? this.rig.version : 0; }

  meta(m) {
    let q = m.userData.pick;
    if (q) return q;
    const g = m.geometry, n = g.attributes.position.count;
    if (!g.boundingSphere) g.computeBoundingSphere();
    q = m.userData.pick = { pos: new Float32Array(n * 3), v: -1, kv: -1, used: [0], sphere: g.boundingSphere.clone() };
    if (m.isSkinnedMesh) {   // weights as plain arrays (they may be quantized in the file)
      const si = g.attributes.skinIndex, sw = g.attributes.skinWeight, idx = new Uint8Array(n * 4), w = new Float32Array(n * 4);
      for (let i = 0; i < n; i++) for (let k = 0; k < 4; k++) { idx[i * 4 + k] = si.getComponent(i, k); w[i * 4 + k] = sw.getComponent(i, k); }
      const used = new Set(); for (let i = 0; i < n * 4; i++) if (w[i] > 0) used.add(idx[i]);
      Object.assign(q, { idx, w, used: [...used], K: new Float32Array(m.skeleton.bones.length * 16) });
    }
    return q;
  }

  // per-bone mesh-space matrices bindInv * bone * boneInverse * bind, and the posed bounding sphere (mesh space)
  bones(m, q) {
    if (q.kv === this.version) return;
    const c = q.sphere.center, pts = [];
    if (!m.isSkinnedMesh) { q.posedSphere = q.sphere; q.kv = this.version; return; }
    const sk = m.skeleton;
    for (const b of q.used) {
      _m.copy(m.bindMatrixInverse).multiply(sk.bones[b].matrixWorld).multiply(sk.boneInverses[b]).multiply(m.bindMatrix);
      _m.toArray(q.K, b * 16); pts.push(c.clone().applyMatrix4(_m));
    }
    const mid = pts.reduce((a, p) => a.add(p), new THREE.Vector3()).divideScalar(pts.length);
    q.posedSphere = new THREE.Sphere(mid, q.sphere.radius + Math.max(...pts.map((p) => p.distanceTo(mid))) + PAD);
    q.kv = this.version;
  }

  posed(m) {
    const q = this.meta(m); this.bones(m, q);
    if (q.v === this.version) return q;
    let src = m.geometry.attributes.position.array; const dst = q.pos;
    const mp = m.geometry.morphAttributes.position, mi = m.morphTargetInfluences;
    if (mp && mi && mi.some((x) => x)) {   // corrective shapes (relative), before skinning as on the GPU
      src = (q.morphed = q.morphed || new Float32Array(src.length)); src.set(m.geometry.attributes.position.array);
      mp.forEach((a, t) => { const w = mi[t], d = a.array; if (w) for (let i = 0; i < src.length; i++) src[i] += w * d[i]; });
    }
    if (!m.isSkinnedMesh) dst.set(src); else {
      const { K, idx, w } = q;
      for (let i = 0, n = src.length / 3; i < n; i++) {
        const x = src[i * 3], y = src[i * 3 + 1], z = src[i * 3 + 2]; let X = 0, Y = 0, Z = 0;
        for (let k = 0; k < 4; k++) {
          const wk = w[i * 4 + k]; if (wk === 0) continue;
          const o = idx[i * 4 + k] * 16;
          X += wk * (K[o] * x + K[o + 4] * y + K[o + 8] * z + K[o + 12]);
          Y += wk * (K[o + 1] * x + K[o + 5] * y + K[o + 9] * z + K[o + 13]);
          Z += wk * (K[o + 2] * x + K[o + 6] * y + K[o + 10] * z + K[o + 14]);
        }
        dst[i * 3] = X; dst[i * 3 + 1] = Y; dst[i * 3 + 2] = Z;
      }
    }
    q.v = this.version;
    return q;
  }

  // nearest hit (mesh-space ray o + t d, both sides) on the kept side of the plane (mesh space) -> t or Infinity
  hitMesh(m, q, o, d, plane) {
    const P = q.pos, I = m.geometry.index.array; let best = Infinity;
    for (let f = 0; f < I.length; f += 3) {
      const a = I[f] * 3, b = I[f + 1] * 3, c = I[f + 2] * 3;
      const e1x = P[b] - P[a], e1y = P[b + 1] - P[a + 1], e1z = P[b + 2] - P[a + 2];
      const e2x = P[c] - P[a], e2y = P[c + 1] - P[a + 1], e2z = P[c + 2] - P[a + 2];
      const px = d.y * e2z - d.z * e2y, py = d.z * e2x - d.x * e2z, pz = d.x * e2y - d.y * e2x;
      const det = e1x * px + e1y * py + e1z * pz; if (det > -1e-14 && det < 1e-14) continue;
      const inv = 1 / det, tx = o.x - P[a], ty = o.y - P[a + 1], tz = o.z - P[a + 2];
      const u = (tx * px + ty * py + tz * pz) * inv; if (u < 0 || u > 1) continue;
      const qx = ty * e1z - tz * e1y, qy = tz * e1x - tx * e1z, qz = tx * e1y - ty * e1x;
      const v = (d.x * qx + d.y * qy + d.z * qz) * inv; if (v < 0 || u + v > 1) continue;
      const t = (e2x * qx + e2y * qy + e2z * qz) * inv; if (t <= 0 || t >= best) continue;
      if (plane && plane.distanceToPoint(_p.copy(d).multiplyScalar(t).add(o)) < 0) continue;
      best = t;
    }
    return best;
  }

  // nearest visible structure on the kept side of the cutting plane; solid (opacity > 0.5) beats ghosted
  pick(raycaster) {
    const t0 = performance.now(), A = this.A, ray = raycaster.ray, clip = A.clip.mode !== 'off';
    A.root.updateMatrixWorld();
    const cand = [];
    for (const m of A.pickables) {
      const q = this.meta(m); this.bones(m, q);
      _s.copy(q.posedSphere).applyMatrix4(m.matrixWorld);
      if (!ray.intersectsSphere(_s)) continue;
      cand.push({ m, enter: Math.max(0, ray.origin.distanceTo(_s.center) - _s.radius) });
    }
    cand.sort((a, b) => a.enter - b.enter);
    let solid = null, any = null;
    for (const { m, enter } of cand) {
      if (solid && enter > solid.distance) break;
      const q = this.posed(m);
      _inv.copy(m.matrixWorld).invert(); _o.copy(ray.origin).applyMatrix4(_inv);
      _d.copy(ray.direction).transformDirection(_inv);   // unit length in mesh space
      const plane = clip ? _plane.copy(A.worldPlane).applyMatrix4(_inv) : null;
      const t = this.hitMesh(m, q, _o, _d, plane); if (t === Infinity) continue;
      const point = _d.clone().multiplyScalar(t).add(_o).applyMatrix4(m.matrixWorld);
      const h = { struct: m.userData.struct, distance: point.distanceTo(ray.origin), point };
      if (m.material.opacity > 0.5) { if (!solid || h.distance < solid.distance) solid = h; } else if (!any || h.distance < any.distance) any = h;
    }
    this.ms = performance.now() - t0;
    return solid || any;
  }

  // world-space box of a structure in the current pose
  bounds(s) {
    const b = new THREE.Box3();
    for (const m of s.meshes) {
      const q = this.posed(m), bb = new THREE.Box3().setFromArray(q.pos);
      b.union(bb.applyMatrix4(m.matrixWorld));
    }
    return { center: b.getCenter(new THREE.Vector3()), size: b.getSize(new THREE.Vector3()).length() };
  }
}

// Floating name label for VR: keeps about the same angular size at any distance.
export class HoverLabel {
  constructor(scene) {
    this.canvas = document.createElement('canvas'); this.canvas.width = 1024; this.canvas.height = 96;
    this.tex = new THREE.CanvasTexture(this.canvas); this.tex.colorSpace = THREE.SRGBColorSpace;
    this.sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.tex, depthTest: false, transparent: true, toneMapped: false }));
    this.sprite.renderOrder = 30; this.sprite.visible = false; this.sprite.center.set(0, 0); scene.add(this.sprite);
    this.text = '';
  }
  show(text, point, eye) {
    if (!text) { this.sprite.visible = false; return; }
    if (text !== this.text) {
      const c = this.canvas.getContext('2d'); c.clearRect(0, 0, 1024, 96); c.font = 'bold 52px system-ui, sans-serif';
      const w = Math.min(1024, c.measureText(text).width + 36);
      c.fillStyle = 'rgba(15,20,28,0.85)'; c.beginPath(); c.roundRect(0, 0, w, 96, 20); c.fill();
      c.fillStyle = '#ffe27a'; c.textBaseline = 'middle'; c.fillText(text, 18, 50, 988);
      this.tex.needsUpdate = true; this.text = text; this.aspect = 1024 / 96;
    }
    const d = eye.distanceTo(point), h = 0.03 * d;
    this.sprite.scale.set(h * this.aspect, h, 1);
    this.sprite.position.copy(point).lerp(eye, 0.05);
    this.sprite.visible = true;
  }
}
