// Materials: one MeshStandardMaterial per mesh, colour by glTF material name from data/structures.json "colours"
// (SPEC: bone ivory, muscle red, tendon white, nerve yellow, artery red, vein blue).
// When the cutting plane is on, materials are double-sided and the inside (back faces) is drawn flat in a
// darker tone, so cut structures look solid.
import * as THREE from 'three';

const ROUGH = { bone: 0.65, cartilage: 0.3, ligament: 0.55, capsule: 0.6, muscle: 0.6, tendon: 0.4, fascia: 0.65,
  bursa: 0.35, nerve: 0.45, artery: 0.4, vein: 0.4, origin: 0.6, insertion: 0.6 };
const CUT = 0.72;   // cut-face brightness

export function makeMaterial(key, colours, clipPlanes) {
  const col = new THREE.Color(colours[key] || '#cccccc');
  const mat = new THREE.MeshStandardMaterial({ color: col, roughness: ROUGH[key] ?? 0.55, metalness: 0,
    clippingPlanes: clipPlanes, envMapIntensity: 0.7 });
  if (key === 'origin' || key === 'insertion') {   // footprints lie on the bone surface
    mat.polygonOffset = true; mat.polygonOffsetFactor = -2; mat.polygonOffsetUnits = -4;
  }
  const uCut = { value: col.clone().multiplyScalar(CUT) };
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uCut = uCut;
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform vec3 uCut;')
      .replace('#include <opaque_fragment>', 'if (!gl_FrontFacing) outgoingLight = uCut;\n#include <opaque_fragment>');
  };
  mat.customProgramCacheKey = () => 'elbowCut';
  mat.userData = { key, baseOpacity: 1 };
  return mat;
}
