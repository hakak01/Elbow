// Elbow rig (data/rig.json, made by tools/build_rig.py; same maths as tools/rig_axes.py pose()):
// - flexion: ulna + radius turn (flex - flexion.rest_deg) about flexion.axis through flexion.point (humerus fixed);
// - rotation: the radius also turns (rot - rotation.rest_deg) about rotation.axis (radial head -> ulnar head centre);
// - twist joints flex1..5 (children of the humerus) turn k/6 of the flexion change, rot1..5 (children of the ulna)
//   k/6 of the rotation change, so tissue blended between two bones turns part of the way round the axis.
// - fix B corrective shapes: glTF morph targets 'flex45' ... 'flex140' (rig.json correctives, made by
//   tools/build_flex.py), weighted by flexion as tools/corrective.py influences(); applied before skinning.
// Angles: flexion 0 = straight, + = flexion; rotation 0 = thumb up, + = supination, - = pronation.
import * as THREE from 'three';

const D2R = Math.PI / 180, NTW = 6;
const M = () => new THREE.Matrix4();
const V = (a) => new THREE.Vector3(...a);
const about = (axis, p, ang) => M().makeTranslation(p.x, p.y, p.z).multiply(M().makeRotationAxis(axis, ang))
  .multiply(M().makeTranslation(-p.x, -p.y, -p.z));

// Call right after loading, before anything moves: meshopt folds position quantization into each file's
// inverse bind matrices. Undo that (positions back to metres) and bind every skinned mesh of all files to
// one skeleton (the first file's bones) with plain inverse bind matrices. (From Shoul3er-vr js/rig.js.)
export function prepareSkins(scene) {
  scene.updateMatrixWorld(true);
  const sk = []; scene.traverse((o) => { if (o.isSkinnedMesh) sk.push(o); });
  if (!sk.length) return null;
  const bones = sk[0].skeleton.bones, shared = new THREE.Skeleton(bones, bones.map((b) => M().copy(b.matrixWorld).invert()));
  const v = new THREE.Vector3();
  for (const m of sk) {
    const Q = M().copy(m.matrixWorld).invert().multiply(m.skeleton.bones[0].matrixWorld).multiply(m.skeleton.boneInverses[0])
      .multiply(m.bindMatrix);
    const pos = m.geometry.attributes.position, a = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) v.fromBufferAttribute(pos, i).applyMatrix4(Q).toArray(a, i * 3);
    m.geometry.setAttribute('position', new THREE.BufferAttribute(a, 3)); prepareMorphs(m, Q);
    m.geometry.computeBoundingBox(); m.geometry.computeBoundingSphere();
    m.bind(shared, m.matrixWorld); m.frustumCulled = false;
  }
  // the other files' copies of the skeleton are no longer used
  for (const o of [...scene.children]) if (o.isBone && o !== bones[0]) o.removeFromParent();
  shared.meshes = sk;
  return shared;
}

// meshopt stores morph deltas quantized like the positions: undo with the linear part of the position fix Q
// (from Shoul3er-vr js/wrap.js)
function prepareMorphs(m, Q) {
  const mp = m.geometry.morphAttributes.position; if (!mp) return;
  const L = new THREE.Matrix3().setFromMatrix4(Q), v = new THREE.Vector3();
  m.geometry.morphAttributes.position = mp.map((a) => {
    const o = new Float32Array(a.count * 3);
    for (let i = 0; i < a.count; i++) v.fromBufferAttribute(a, i).applyMatrix3(L).toArray(o, i * 3);
    return new THREE.BufferAttribute(o, 3);
  });
}

// weights of the corrective shapes at absolute flexion f: hat functions over [rest, ...keys] (tools/corrective.py)
export function influences(C, f) {
  const nodes = [C.rest_deg, ...C.keys_deg], w = C.keys_deg.map(() => 0), n = nodes.length;
  if (f <= nodes[0]) return w;
  if (f >= nodes[n - 1]) { w[w.length - 1] = 1; return w; }
  let i = 0; while (f > nodes[i + 1]) i++;
  const t = (f - nodes[i]) / (nodes[i + 1] - nodes[i]);
  if (i > 0) w[i - 1] = 1 - t;
  w[i] = t;
  return w;
}

export class Rig {
  // skel: shared skeleton (still in the file frame = model frame); data: rig.json
  constructor(skel, data) {
    this.data = data; this.bone = {};
    for (const b of skel.bones) this.bone[(b.userData.name || b.name).replace(/^rig:?/, '')] = b;
    this.names = data.joints.names; this.parent = {};
    data.joints.names.forEach((n, i) => { this.parent[n] = data.joints.parents[i] >= 0 ? data.joints.names[data.joints.parents[i]] : null; });
    this.restW = {}; for (const n of this.names) this.restW[n] = this.bone[n].matrixWorld.clone();
    const F = data.flexion, R = data.rotation;
    this.fa = V(F.axis).normalize(); this.fp = V(F.point); this.ra = V(R.axis).normalize(); this.rp = V(R.point);
    this.range = { flex: F.range_deg, rot: R.range_deg };
    this.rest = { flex: F.rest_deg, rot: R.rest_deg };
    this.presets = data.presets || {};
    this.version = 0; this.onPose = () => {}; this.anim = null;
    this.corr = data.correctives || null;   // corrective shapes: meshes that carry them + their target indices
    this.morphs = !this.corr ? [] : (skel.meshes || []).filter((m) => m.morphTargetDictionary)
      .map((m) => ({ m, idx: this.corr.names.map((n) => m.morphTargetDictionary[n]) }));
    this.ok = this.names.every((n) => this.bone[n]);
    if (!this.ok) console.warn('rig joints missing in the models');
    this.set(...(this.presets['extension (anatomical position)'] || [this.rest.flex, this.rest.rot]));
  }

  // joint -> world matrix change from the rest pose (model frame), as tools/rig_axes.py pose()
  poseMatrices(flex, rot) {
    const df = (flex - this.rest.flex) * D2R, dr = (rot - this.rest.rot) * D2R;
    const Mu = about(this.fa, this.fp, df), out = { humerus: M(), ulna: Mu, radius: Mu.clone().multiply(about(this.ra, this.rp, dr)) };
    for (let k = 1; k < NTW; k++) {
      out['flex' + k] = about(this.fa, this.fp, df * k / NTW);
      out['rot' + k] = Mu.clone().multiply(about(this.ra, this.rp, dr * k / NTW));
    }
    return out;
  }

  set(flex, rot, keepAnim) {
    if (!keepAnim) this.anim = null;
    if (!this.ok) return;
    flex = THREE.MathUtils.clamp(flex, ...this.range.flex); rot = THREE.MathUtils.clamp(rot, ...this.range.rot);
    this.flex = flex; this.rot = rot;
    const P = this.poseMatrices(flex, rot), W = {};
    for (const n of this.names) W[n] = P[n].clone().multiply(this.restW[n]);
    for (const n of this.names) {
      const b = this.bone[n], pa = this.parent[n];
      const local = pa ? M().copy(W[pa]).invert().multiply(W[n]) : W[n];
      local.decompose(b.position, b.quaternion, b.scale);
    }
    if (this.corr) {
      this.cw = influences(this.corr, flex);
      for (const { m, idx } of this.morphs) idx.forEach((k, i) => { if (k !== undefined) m.morphTargetInfluences[k] = this.cw[i]; });
    }
    this.version++; this.onPose();
  }

  // smooth move to a preset (seconds)
  animateTo(flex, rot, secs = 0.8) { this.anim = { f0: this.flex, r0: this.rot, f1: flex, r1: rot, t: 0, T: secs }; }
  update(dt) {
    const a = this.anim; if (!a) return;
    a.t = Math.min(a.T, a.t + dt); const s = a.t / a.T, e = s * s * (3 - 2 * s);
    this.set(a.f0 + (a.f1 - a.f0) * e, a.r0 + (a.r1 - a.r0) * e, true);
    if (a.t >= a.T) this.anim = null;
  }
}
