# PROGRESS (updated 2026-12-07, Session 3 done)

## Done (Session 3) — run in order: `python3 -I tools/build_models.py` (Session 2, ~35 s) → `tools/build_rig.py` (~10 s)
→ `tools/opensim_axes.py` (~20 s) → `tools/check_rig.py` (~2 min). All with `python3 -I`.
- Owner answers: Q1 yes (forearm to scan position), Q2 free papers only, ligaments after Session 3, Q3 licences unchanged.
- Forearm moved to the BodyParts3D scan position (tools/scanpose.py): ulna 4.3 mm (rotation 0.96°), radius 5.9 mm
  (0.35°), up and slightly back. Tissues followed through the skin weights. Radial fovea centre → capitellum centre
  8.7 → 3.3 mm. data/landmarks.json = new rest pose (old atlas points kept in it as atlas_pose_points).
- Rig (data/rig.json, tools/rig_axes.py): humerus fixed; flexion axis = capitellum centre ↔ trochlea centre (0.6° from
  the epicondyle line); rotation axis = radial head centre → ulnar head centre. Atlas rest pose measured = 14.0° flexion,
  86.5° supination (0 = thumb up at 90°, radial styloid method). Ranges: flexion 0–140 (SPEC), rotation ±90 (provisional).
- models/*.glb now skinned: 3 bones + 10 twist joints (flex1–5, rot1–5 turn k/6 of the angle), 103 objects, 1.9 MB, valid.
  Weights (tools/rig_weights.py): muscles origin → insertion; supinator + PIN with radius; capsule/RCL/UCL/triceps bursa
  stretch humerus↔ulna; annular lig. with ulna; ulnar n. humerus down to 20 mm below the elbow centre, then ulna; radial
  and median n. humerus → ulna at joint level (so rotation does not move them); radial branches ulna → radius at the
  supinator; other nerves/vessels humerus above the joint, nearest forearm bone below. 'moves_with' in structures.json.
- Holzbaur 2005 check (Arm26 + MyoArm copies; simtk.org blocked): rotation axis 0.6° apart, 1.6–1.7 mm offset (good).
  Flexion axis 9.0° apart, 1.8–2.6 mm offset: ours tilts 3.9° varus to the humeral shaft, Holzbaur's 4.7° valgus.
- Collision check (data/raw/check_rig.txt): bone into bone ≤ 1.0 mm in all poses; radial head–capitellum gap 4.8–5.4 mm.
  Tissue vertices newly > 1 mm inside bone (of 100,191): 90° supination 202; 90° neutral 1,750; 90° pronation 3,980;
  140° neutral 4,214; 140° pronation 5,936 (worst: brachialis, biceps, FDS, brachioradialis). 2,363 are inside at rest.

## Findings
- Carrying angle at full extension (ulnar vs humeral shaft): ours 4.8° VARUS, Holzbaur 13.9° valgus. Same with other
  axis fits of our humerus (revolution fit −1.6°, trochlea only +0.7°): it comes from the BodyParts3D bone shapes and
  the scan position, not from the fit. The atlas pose shows it too (forearm 3.6° medial to the humeral line).
- Plain skinning cannot squeeze tissue: at 140° the brachialis/biceps are caught between coronoid/radial head and
  humerus; in pronation the radius sweeps through tissue that stays with the ulna.

## Next
- Session 4: accuracy checks (data/checks.json + tools/check.py). Ligament session after that (free papers only).
- Corrective shapes (morph targets that push tissue out of bone at 140° and full pronation, as Shoul3er-vr Phase D2):
  owner decides when (see question 3).

## Open questions for the owner
1. Carrying angle 4.8° varus: keep the BodyParts3D anatomy, or tilt the forearm into valgus (needs a source value)?
2. Rotation limits: ±90° from the Holzbaur model for now. Which clinical values (and source) do you want?
3. Corrective shapes: before Session 4, or after the viewer (Session 5)?
