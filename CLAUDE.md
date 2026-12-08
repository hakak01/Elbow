# CLAUDE.md — Right elbow VR (read this, PROGRESS.md and SPEC.md first)

## Rules
1. Never open or print .blend, .glb, .obj, .stl, .png, .zip or other binary/large files. Inspect them only with scripts that print 20 lines or fewer.
2. Pipe long output through `tail -20`; use -q for pip/npm/git.
3. Keep each code file under ~300 lines. Edit files; don't rewrite whole files.
4. Don't re-read a file already read this session unless it changed. No screenshots unless asked.
5. No frameworks, bundlers or test suites. Plain HTML + ES modules; three.js from a CDN via importmap.
6. Raw downloads go in data/raw/ (git-ignored). Commit only code, data/*.json and final models/.
7. Never guess anatomy: every built attachment point needs a source; if unsure write TODO and ask.
8. Ask the owner before any big choice. Explain in short, simple English (owner is a surgeon, not a programmer).
9. One session task, then stop. At the end: update PROGRESS.md (done / next / open questions), update this file if rules or layout changed, commit, push, tell the owner what to test and to type /clear.
10. Reuse code from Han-vr (hand) and Shoul3er-vr (shoulder) when attached: tools/glbio.py, boneswap.py, zsel.py, build_assets.py; viewer js/.

## Atlas facts (checked in Session 1)
- data/raw/zblend/Z-Anatomy/Startup.blend (307 MB, from Z-Anatomy.zip, 87 MB). Load: `bpy.ops.wm.open_mainfile` (~50 s). Metres, +Z up, right side x < 0, right names end ".r".
- Systems = collection prefix: 1 bones, 2 muscle attachments (".or" origin, ".er" insertion), 3 joints/ligaments, 4 muscles/fascia, 5 vessels (curves), 7 nerves (curves), 9 skin regions. ".j" objects are labels (0 triangles).
- Selecting by box alone picks trunk/thigh parts; filter by hierarchy (chain) and names.
- BodyParts3D mirror (more detailed bones): data/raw/bp3d, STL in mm. Clone with --filter=blob:none, check out single files. NEVER run `git ls-tree -l` on it.

## File map
- SPEC.md (full task), PROGRESS.md, CREDITS.md, INVENTORY.md (Session 1 report), docs/SOURCES.md (papers for missing items)
- tools/zdump.py — bpy: every atlas object → data/raw/z_objects.tsv; tools/inventory.py → INVENTORY.md
- tools/build_models.py — Session 2 build (bpy, ~35 s): extract → bone swap → landmarks → crop → smooth → export
  models/*.glb (meshopt), data/raw/models_raw/*.glb (uncompressed, for Python tools), data/landmarks.json, data/structures.json
- tools/ecfg.py (what goes in, groups, materials, colours), landmarks.py (fits; runs alone on data/raw/bones_full.npz),
  crop.py (cut + caps), structures.py; from Shoul3er-vr: boneswap.py, subdiv.py, glbio.py
- tools/build_rig.py — Session 3 (~10 s, run AFTER build_models.py, which rewrites landmarks.json and unskinned models):
  scanpose.py (forearm → BodyParts3D scan position), rig_axes.py (axes, angle definitions, pose(), twist weights),
  rig_weights.py (who follows which bone), rgeom.py (SDF, rotations), glbskin.py (from Shoul3er-vr + new rest positions)
  → skinned models/*.glb, data/rig.json, data/landmarks.json (rig rest pose), data/raw/{bones_rig,rig_rest}.npz,
  data/raw/landmarks_atlas.json (Session 2 landmarks, read by build_rig.py on reruns)
- tools/build_ligaments.py — ligament session (~3 s, run AFTER build_models.py and BEFORE build_rig.py): MCL anterior +
  posterior bundles, RCL, LUCL as bands between published footprints. ligfoot.py (landmarks: sublime/supinator tubercle,
  RC joint line; footprint centres; sources), band.py (band mesh laid over bone, taut from the ligament side).
  Bands are laid in the rig rest pose, moved back to the atlas pose with rig_weights band weights, appended to
  data/raw/models_raw/ligaments.glb (glbio.append) -> data/ligaments.json + structures.json entries.
  ecfg.REPLACED leaves out the atlas 'Ulnar collateral ligament' and 'Radial collateral ligament'.
  Full rebuild order: build_models -> build_ligaments -> fix_coronoid -> build_rig -> build_flex -> opensim_axes
  -> check_rig -> check -> sections
- tools/fix_coronoid.py — fix C option A (~4 min, AFTER build_ligaments, BEFORE build_rig): anterior capsule laid
  onto the bones deep to the brachialis, attached 2.36 mm below the coronoid tip (Ablove 2006); brachialis off the
  ulna above 10.13 mm and on it below; median nerve moved towards the tip until it meets the brachialis. Works in
  the rig REST pose: restmap.py (atlas <-> rest with the exact build_rig weights; coronoid Frame), hfield.py (lines along one
  direction, taut-sheet 'membrane', red-green refine, winding number, shell partner, attach_tip). Capsule triangles
  near the tip refined 6912 -> ~19.8k. Writes models_raw ligaments/muscles/nerves.glb in place (glbio.set_positions /
  append) with asset.extras.fix_coronoid = true: a 2nd run refuses (rerun build_models + build_ligaments first).
  Report: data/fix_coronoid.json.
- tools/build_flex.py — fix B (~15 min, AFTER build_rig): flexion corrective shapes = glTF morph targets 'flex45',
  'flex90', 'flex115', 'flex140' on muscles/nerves/vessels/ligaments (relative, rest frame, applied BEFORE skinning;
  weight = hat functions over [rest 13.99, 45, 90, 115, 140], same at every rotation: tools/corrective.py, src/rig.js
  influences()). Per key (forearm neutral): flexfield.py push (tissue in front of the joint moved off the nearest bone along
  its normal, mixed 50 % with away-from-axis on the medial side; capsule/ligaments not pushed; deep branch of the radial nerve
  fades out within 40 mm of the fork; amplitudes fitted to the Hackl/Unlu nerve targets and kept in data/raw/flex_fits.json:
  `build_flex.py --reuse` skips the fit, ~10 min) + collide (out of bone, spread over the mesh). Writes
  data/raw/correctives.npz (read by check_geom / check_rig), data/raw/models_flex/*.glb, models/*.glb, rig.json
  'correctives', data/flex.json (report), data/raw/flex_log.txt. Reads data/raw/models_rig/*.glb (build_rig output).
- tools/check_flex.py — fix B check measures (Unlu portal pins, Murray moment arm by excursion, Hackl Injury PIN at
  the radial head surface, Wright 2001 ulnar nerve length), used by check.py.
- tools/opensim_axes.py — Holzbaur 2005 axis check (data/raw/opensim/: Arm26 + MyoArm downloads) → rig.json opensim_check
- tools/check_rig.py — poses the rig, bone/tissue collision table → data/raw/check_rig.txt + rig.json collision_check
- tools/check.py — Session 4 accuracy checks (~4 s, after build_rig.py): data/checks.json (definitions, pass ranges,
  sources) → PASS/FAIL table, data/check_results.json, data/raw/check_report.txt. PIN measures (Kamineni, Arrigoni,
  Calfee lateral view + supinator SDF): tools/check_pin.py. Miller 1995 slices (nerve-capsule/bone in 1 mm slices,
  median of the 5 possible 5 mm grids): tools/check_miller.py. Geometry: tools/check_geom.py
  (posed landmarks, nerve centre lines by Laplacian shrink of the tubes, Cyl = angle around the forearm axis).
  Ligament rows (lig_*): tools/check_lig.py (footprints from data/ligaments.json, posed with the rig); also the
  Ablove rows cap_cor_ab / bra_cor_ab (attach_tip: first tissue point < 0.5 mm from the ulna, sagittal slab).
  'PIN' = Z-Anatomy 'Deep branch of radial nerve' (its 'Posterior interosseous nerve' object runs deeper, from 27 mm).
- tools/sections.py — check 5: 5 mm slices at 90° flexion → data/raw/sections_90.svg + .txt (nerve-bone distances)
- data/needed.json (SPEC list + name patterns), landmarks.json, structures.json (moves_with = mean skin weights), rig.json,
  ligaments.json (ligament landmarks + footprints, rest pose), fix_coronoid.json (fix C constants, sources, results)
- Frames: atlas = metres, +z up, +y posterior; model/glTF = (atlas x, z, -y): +y up, +z anterior; right arm lateral = -x
- Rig angles: flexion + = flexion (0 = straight); rotation + = supination, 0 = thumb up at 90° (radial styloid method)
- data/upload/ = owner's PDFs (git-ignored, never commit).
- Viewer (Session 5; site = repo root on GitHub Pages, https://hakak01.github.io/Elbow/; .nojekyll): index.html (importmap
  three@0.170.0 from jsDelivr) + src/: main.js (load models/*.glb + data/structures.json + data/rig.json, desktop orbit,
  mouse names, loop), rig.js (prepareSkins from Shoul3er-vr; Rig = rig_axes.pose() in JS, presets from rig.json),
  anatomy.js (layers = structures.json groups, ghost, hide/isolate, cutting plane), looks.js (colours = structures.json
  colours, cut faces), pick.js (CPU picking of skinned meshes: posed copies, nearest-sphere first; VR name label),
  menu.js (Move / Layers / Search / Tools + info panel), panel.js (canvas UI, from Shoul3er-vr), xr.js (Quest: wrist menu,
  pointer, grip move, two-hand scale, passthrough room clear/dimmed, VR <-> passthrough switch), forearm.js (hold the
  forearm: grip on it = flexion by hand angle round the flexion axis + pronation/supination by hand turn; desktop drag /
  Shift+drag). Right/left = Anatomy.side group mirrored in x (anatomy.js setSide); rig maths stay in the model frame.
  Viewer reads only models/, data/structures.json, data/rig.json.
- tools/check_viewer.mjs — headless viewer test (Playwright; CDN blocked here, so three@0.170.0 from data/raw/node3:
  `cd data/raw/node3 && npm init -y && npm install three@0.170.0`). Run `node tools/check_viewer.mjs` from the repo root.
  XR controller spaces use .matrix (matrixAutoUpdate false): simulated controllers must set .matrix.
