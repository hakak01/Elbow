// Registry of structures (data/structures.json) + layer show/ghost, per-structure hide/ghost/isolate,
// cutting plane and selection highlight. Adapted from Shoul3er-vr js/anatomy.js.
import * as THREE from 'three';
import { makeMaterial } from './looks.js';

export const LAYERS = [['bones', 'Bones'], ['ligaments', 'Ligaments & capsule'], ['muscles', 'Muscles & tendons'],
  ['nerves', 'Nerves'], ['vessels', 'Vessels'], ['attachments', 'Origins / insertions']];
const GHOST = 0.25, HALF = 0.14;   // ghost opacity; half size (m) of the cutting-plane range around the joint centre
const AXES = { sagittal: new THREE.Vector3(1, 0, 0), axial: new THREE.Vector3(0, 1, 0), coronal: new THREE.Vector3(0, 0, 1) };
const HIGHLIGHT = new THREE.Color('#ffd54a'), BLACK = new THREE.Color(0);

export class Anatomy {
  // root: Group the user moves; scene: all loaded models (model frame); info: structures.json;
  // centre: [x,y,z] model point put at the root origin (elbow joint centre)
  constructor(root, scene, info, centre) {
    this.root = root; this.info = info;
    this.layers = {}; for (const [k, label] of LAYERS) this.layers[k] = { label, on: k !== 'attachments', opacity: 1 };
    this.structs = []; this.isolated = null; this.selected = null; this.onChange = () => {};
    this.worldPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 1e6);
    this.clipPlanes = [this.worldPlane];
    this.clip = { mode: 'off', pos: 0.5, flip: false };
    this.center = new THREE.Group(); this.center.position.copy(new THREE.Vector3(...centre)).negate();
    this.side = new THREE.Group(); this.side.add(this.center); this.center.add(scene); root.add(this.side);
    this.left = false;   // left elbow = the right one mirrored (x -> -x) about the joint centre
    this.box = new THREE.Box3(new THREE.Vector3(-HALF, -HALF, -HALF), new THREE.Vector3(HALF, HALF, HALF));

    const byNode = new Map(info.structures.filter((e) => e.node).map((e) => [e.node, e]));
    for (const node of [...scene.children]) {
      if (node.isBone) continue;   // skeleton (rig.js)
      const e = byNode.get(node.userData.name || node.name);
      if (!e) { console.warn('not in structures.json', node.name); continue; }
      const s = { ...e, layer: e.group, node, meshes: [], ghost: false,
        defHidden: e.visible === false && e.group !== 'attachments' };
      s.hidden = s.defHidden;
      node.traverse((m) => {
        if (!m.isMesh) return;
        const key = (m.material && m.material.name) || e.group;
        m.material = makeMaterial(key, info.colours, this.clipPlanes);
        m.userData.struct = s; s.meshes.push(m);
      });
      this.structs.push(s);
    }
    this.structs.sort((a, b) => a.name.localeCompare(b.name));
    this.apply();
  }

  visibleOf(s) {
    const L = this.layers[s.layer];
    if (!L || !L.on || s.hidden) return false;
    if (this.isolated && !this.isolated.has(s)) return false;
    return L.opacity > 0.01;
  }

  apply() {
    for (const s of this.structs) {
      const vis = this.visibleOf(s), op = this.layers[s.layer].opacity * (s.ghost ? GHOST : 1), tr = op < 0.999;
      for (const m of s.meshes) {
        m.visible = vis;
        const mat = m.material; mat.opacity = op;
        if (mat.transparent !== tr) { mat.transparent = tr; mat.depthWrite = !tr; mat.needsUpdate = true; }
        mat.emissive.copy(s === this.selected ? HIGHLIGHT : BLACK).multiplyScalar(0.35);
      }
    }
    this.pickables = this.structs.filter((s) => this.visibleOf(s)).flatMap((s) => s.meshes);
    this.onChange();
  }

  setLayer(layer, on) { this.layers[layer].on = on; this.apply(); }
  setLayerOpacity(layer, v) { this.layers[layer].opacity = v; this.apply(); }
  select(s) { this.selected = s; this.apply(); }
  toggleHide(s) { s.hidden = !s.hidden; if (s.hidden && this.selected === s) this.selected = null; this.apply(); }
  toggleGhost(s) { s.ghost = !s.ghost; this.apply(); }
  isolate(s) {
    this.isolated = new Set([s]);
    this.layers[s.layer].on = true; if (this.layers[s.layer].opacity < 0.05) this.layers[s.layer].opacity = 1;
    s.hidden = false; this.apply();
  }
  // back to the start: every layer on (origins/insertions off), fascia hidden, nothing ghosted or isolated
  showAll() {
    this.isolated = null;
    for (const s of this.structs) { s.hidden = s.defHidden; s.ghost = false; }
    for (const [k] of LAYERS) { const L = this.layers[k]; L.on = k !== 'attachments'; if (L.opacity < 0.05) L.opacity = 1; }
    this.apply();
  }
  search(q) {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) return this.structs;
    return this.structs.filter((s) => words.every((w) => s.name.toLowerCase().includes(w)));
  }

  // Right / left elbow: mirror image in x (lateral is -x on the right, +x on the left). three.js flips the
  // face winding of mirrored meshes itself; the rig, picking and grabbing work in the (unmirrored) model frame.
  setSide(left) {
    this.left = left; this.side.scale.x = left ? -1 : 1; this.root.updateMatrixWorld(true); this.updateClip();
    document.title = (left ? 'Left' : 'Right') + ' Elbow VR';
  }

  setClip(mode) {
    const wasOn = this.clip.mode !== 'off', on = mode !== 'off';
    this.clip.mode = mode;
    if (wasOn !== on) for (const s of this.structs) for (const m of s.meshes) {
      m.material.side = on ? THREE.DoubleSide : THREE.FrontSide; m.material.needsUpdate = true;
    }
    this.updateClip();
  }
  updateClip() {
    const c = this.clip;
    if (c.mode === 'off') { this.worldPlane.set(new THREE.Vector3(0, 1, 0), 1e6); return; }
    const n = AXES[c.mode].clone(), k = c.mode === 'sagittal' ? 'x' : c.mode === 'axial' ? 'y' : 'z';
    const p = new THREE.Vector3(); p[k] = this.box.min[k] + c.pos * (this.box.max[k] - this.box.min[k]);
    if (c.flip) n.negate();
    this.worldPlane.setFromNormalAndCoplanarPoint(n, p).applyMatrix4(this.side.matrixWorld);
  }
  // Is a world point on the visible side of the cutting plane?
  kept(pt) { return this.clip.mode === 'off' || this.worldPlane.distanceToPoint(pt) >= 0; }
}
