# PROGRESS (updated 2026-12-08, fix B done: flexion corrective shapes in the models + viewer; branch ccr-d889af64-o82sl1, NOT yet on main)

## Fix B — flexion corrective shapes (owner answer 24; papers = owner PDFs, never committed)
- What: the soft tissue in front of the joint now opens up as the elbow flexes. glTF morph targets 'flex45', 'flex90',
  'flex115', 'flex140' on 70 meshes (muscles 31, nerves 15, vessels 16, ligaments 7), applied BEFORE skinning, weight =
  hat functions over [rest 14, 45, 90, 115, 140] deg, the same at every forearm rotation. Models 2.6 MB (was 2.1).
  Code: tools/build_flex.py (~20 min, run after build_rig), flexfield.py, corrective.py; viewer: src/rig.js, src/pick.js.
- How (tools/flexfield.py): each key = push in front of the joint, off the nearest bone along its normal, mixed 50 % with
  "away from the flexion axis" on the MEDIAL side only (fitted: bone normal alone moved the median nerve between the
  Miller slices without opening the gap); then a push back out of bone where skinning drove tissue into it.
  Capsule/ligaments are NOT pushed (they stay on the bone; O'Driscoll 1990: least tense at 80 deg = slack), only freed from bone.
  Deep branch of the radial nerve fades back to its own course within 40 mm of the fork (Hackl 2015 Injury: no change with
  flexion). Amplitudes (medial / lateral, mm): 45: 2.8 / 3.0, 90: 6.1 / 9.5, 115: 10.2 / 10.5, 140: 13.1 / 3.7.
- Targets (data/flex.json): Hackl 2015 CORR 90 deg: median nerve-coronoid tip +3.7, radial nerve-anterior radial head +3.0 mm;
  other angles from the Unlu 2006 ratios (full flexion / 90 deg: median 1.66, radial 0.21). Reached: 45 deg 8.3 / 8.0 mm,
  90 deg 10.1 / 9.5 (goal 10.1 / 9.5), 115 deg 11.4 / 6.2 (goal 11.4 / 8.3), 140 deg 11.8 / 4.3 (goal 12.6 / 7.1) = median / radial.
- Checks: 118 rows: 57 PASS, 27 FAIL, 33 INFO, 1 OWNER (before fix B, with the new rows: 51 / 41 / 25 / 1).
  Now PASS: median-tip change +3.71 (Hackl 3.7), radial-head change +3.00 (3.0); Miller median-capsule 10.1 mm (paper 10.0;
  was 0.8), radial-capsule 7.6 (7.2; was 11.7 with touching in some grids), both "farther in flexion" rows, median farther than
  radial; Unlu median-anteromedial +5.35 (paper +5.0) and superomedial +1.15; Hackl Injury A1/A2 4.7 / 6.7 mm (PASS ranges 1.5-13.9 / 2.2-20.2).
- Bone collisions (check_rig, tissue points > 1 mm in bone, muscles / ligaments / nerves / vessels): forearm neutral 90 deg
  1215 / 107 / 129 / 313 -> 0 / 1 / 0 / 0; 140 deg 2624 / 298 / 516 / 932 -> 0 / 1 / 0 / 0. Pronated 90 deg still 2554 / 6 / 332 / 650
  (shapes are made for neutral rotation; supinated 90 deg: 22 muscle points). Viewer vs Python: 0.1 mm (meshopt rounding).
- Viewer test: 29 PASS, 0 FAIL (tools/check_viewer.mjs). Not testable here: the real Quest (fps with 70 morph-target meshes).
- Murray moment-arm rows set to INFO: the model's muscle meshes are not tendon lines (slab-centroid path: biceps 5.0 mm at 90 deg,
  brachialis and brachioradialis negative; a straight line insertion -> 60 mm above the axis gives biceps 42.9 = in range,
  brachialis 43.9 (paper 20-35), brachioradialis 13.1 (40-80)). Wright 2001 ulnar nerve: model path +24-28 % from 10 to 90 deg,
  the nerve does not slide (paper: slides 5.1 mm, strain +29 %); INFO.
- Known problems (still FAIL): 90 deg axial rows (rad_cap_90, med_tro_90, med_ant_90, rad_ant_90 + diffs; see question 25);
  Hackl Injury PIN D2 / B2 (model crosses ~14 mm too proximal: atlas course, question 8); Arrigoni PIN order rows,
  pin_sup_keep_sup 0.756 (was 0.82; range 0.8-1.0; cause not checked, the shapes move the nerve strands near the fork), pin_rh_sup;
  Unlu radial-anterolateral +90 deg -4.0 and median-superomedial beyond 90 deg -4.3 (the pin model is an assumption: question 26);
  3 ligament rows (unchanged). Radial nerve at 115-140 deg stays 2-3 mm short of its Unlu-ratio goal (the deep branch is the closest nerve point).
- Papers: Unlu, Hackl Injury, Murray, O'Driscoll, Wright 2001 used (docs/SOURCES.md). Missing: Thoreux, Gelberman, Diliberti, Wright 1996.


## Owner answers 22-24 (2026-12-08)
- 22 yes: forearm-grab / passthrough / right-left work merged to main (fast-forward) for the Quest test.
- 23 later: hand tracking (bare hands) not now.
- 24 yes: next session = fix B. Papers asked from the owner (PubMed links, docs/SOURCES.md "Fix B sources"):
  Thoreux 2006, Unlu 2006, Hackl 2015 (Injury, PIN 3-D), Murray 1995, Gelberman 1998 (must);
  O'Driscoll 1990, Diliberti 2000, Wright 1996, Wright 2001 (helpful). Open text read by Claude: Cushing 2019.

## Session 5 follow-up — owner requests: passthrough, grab to flex/extend and pronate/supinate, right <-> left (viewer only)
- Passthrough already existed (page button, now "Enter Passthrough (MR)"). New in the headset (bottom of the menu):
  "Room: clear / dimmed" (dimmed = dark see-through sphere, opacity 0.8, room still visible; three.js always clears
  to transparent in passthrough, so a background colour cannot do it) and "Passthrough" / "Full VR" (ends the session
  and starts the other; if the browser wants a fresh click, the page button lights up). Full VR stays a real VR
  session (Quest boundary on).
- src/forearm.js (new): squeeze the grip with the controller ON the forearm (within 2 cm soft tissue + 3 cm reach of
  ulna/radius, nearer them than the humerus, >= 25 mm from the flexion axis) -> the forearm follows the hand:
  hand angle round the flexion axis = flexion; hand turn about the forearm axis = pronation/supination (turns
  measured in the ulna frame; the flexion-axis part is removed, axes are 96 deg apart, so an arc never adds rotation).
  At the end of a range the forearm stops, haptic tick, grip slips (no lag back). Right hand pointing at a forearm
  structure + squeeze also works with the Move tab open. Grip anywhere else = move the model (as before).
  Label shows "Flexion 92° · supination 40°". Move tab: Off / Flex + rotate / Flex only / Rotate only.
  Desktop/phone (Move tab on screen): drag forearm = flexion, Shift + drag = rotation (0.5 deg/px), click = select.
- Right/left: Move tab "Right elbow / Left elbow (mirror)" = the right model mirrored in x about the joint centre
  (Anatomy.side group). Rig, picking, grab maths stay in the unmirrored model frame; desktop camera mirrored too.
  Page shows RIGHT/LEFT elbow, title changes. No structure name says right or left.
- tools/check_viewer.mjs: 27 PASS, 0 FAIL (16 new). Simulated controller through the real XR events, right AND left:
  hand arc -20 deg -> 70 / 0 (exact), hand turn +30 deg -> 70 / +30, past +85 stops at 85 + haptic, 10 back -> 75,
  "Flex only" keeps rotation 0, grip on humerus moves the model; left = mirror (radial head x mirrored 0.000 mm,
  pick from +x = Radius); desktop drag flex -9.5 / rot 0, Shift+drag rot -34.6 / flex 0, click selects; room
  dim/clear; menu buttons do not overlap. Not testable here: real Quest feel, haptics, VR<->MR switch.

## Session 5 — Quest 3 VR viewer + desktop fallback (no model or rig file changed)
- Site = repo root: index.html + src/*.js (plain ES modules, three.js 0.170.0 from jsDelivr, no build step), .nojekyll.
  Address once GitHub Pages is on: https://hakak01.github.io/Elbow/ . Reuses the Shoul3er-vr viewer (panel, menu, WebXR,
  anatomy registry, prepareSkins); new: src/rig.js (same maths as tools/rig_axes.py pose()), src/pick.js.
- Loads the 6 models/*.glb (2.1 MB) + data/structures.json + data/rig.json: 105 structures, 248,649 triangles
  (limit 500k), 104 draw calls, all skinned to one 13-joint skeleton.
- Panel (desktop on screen; VR on the left controller): Move = flexion slider 0-140, rotation slider -80 (pronation) to
  +85 (supination), presets full extension (0/+85), 90 pronation (90/-80), 90 neutral (90/0), 90 supination (90/+85),
  animated 0.8 s. Layers = bones, ligaments & capsule, muscles & tendons, nerves, vessels, origins/insertions (off at
  start): show toggle + ghost (opacity) slider each. Search (on-panel keyboard). Tools = cutting plane off / axial /
  sagittal / coronal + position + flip (model axes, i.e. fixed to the humerus), names on pointing on/off, fps.
  Info panel: name, layer, status, source, "moves with" (rig weights), Hide/Show, Ghost, Isolate, Show all, Focus.
- VR: Enter VR / Enter MR (passthrough) buttons; Exit VR button at the bottom of the menu. Elbow placed life size 45 cm in
  front, 25 cm below eye level, anterior side towards you. Grip = grab/turn, both grips = scale (0.5-12x). Right pointer:
  name label at the pointed spot (once the pointer slows, < ~10 deg/s), trigger = select or press menu buttons.
- Colours from structures.json (SPEC): bone ivory, muscle red, tendon white, nerve yellow, artery red, vein blue;
  capsule/ligament off-white. Antebrachial and brachial fascia hidden at start (they cover everything; find them in Search).
- Picking skinned meshes on the CPU (no extra library): posed vertex copies only after a pose change and only for
  meshes whose posed bounding sphere the ray crosses; nearest first, early stop. Desktop test: ~6 ms per pick,
  ~15 ms just after a pose change (was 17 / 60 ms with plain three.js raycasting). Quest speed not yet measured.
- tools/check_viewer.mjs (headless Chromium, software GL) all PASS: the 4 presets match tools/rig_axes.py pose() for 5
  landmarks (0.0000 mm) and skinned bone vertices (0.0001 mm); picking from lateral at the radial head = Radius; preset
  button and sliders; simulated VR controller (name, select, grip moves 100 mm with the hand); pixels drawn; 0 errors.
- Not done here: real headset test (no Quest in the cloud), Quest fps. GitHub Pages must be switched on by the owner
  (the API is blocked from this session).
- Owner 21 yes: Session 5 merged to main (fast-forward).


## Fix C, option A (owner: 12 yes, 13 yes, 16 "A with Ablove", 17 yes = ligament session merged to main;
## 18 yes = keep the 4.6 mm nerve move, fix the 90 deg gap in fix B; 19 later; 20 yes = merged to main)
- Problem found: the atlas front capsule ran INSIDE the brachialis over the whole front of the joint (~500 of 3456
  capsule points, from 8 mm below to 41 mm above the coronoid tip); the brachialis touched the ulna 5-6 mm below the tip.
- tools/fix_coronoid.py (run after build_ligaments, before build_rig; ~4 min). Works in the rig rest pose (joint
  closed) and writes back to the atlas pose with the same weights build_rig uses (error < 0.01 mm):
  1. Capsule front wall laid back onto the bones as a taut sheet (spans the fossae, ~0.5 mm sag), attached on the
     coronoid from 2.36 mm below the tip (Ablove 2006: 2.36 +/- 0.39); above that line ~1.1 mm off the tip. Median
     move 3.4 mm (max 7.4). Mesh refined near the tip (6912 -> 19782 triangles) so it can wrap the tip. Thickness
     kept at the atlas 0.5 mm (Shimura: 1.7-2.6 mm, not modelled).
  2. Brachialis: deep surface >= 1.5 mm in front of the capsule (0.5 gap + 1.0 because capsule and muscle follow the
     bones differently when the elbow straightens), >= 1.3 mm off the ulna above 10.13 mm (Ablove), and laid on the
     ulna below that where the capsule ends (~11 mm).
  3. Median nerve moved towards the coronoid tip (smooth bump, 15 mm wide) until it meets the brachialis: 4.6 mm.
- Checks: 81 rows (2 new: cap_cor_ab, bra_cor_ab): 43 PASS, 25 FAIL, 12 INFO, 1 OWNER (was 41 / 25 / 12 / 1).
  New PASS: capsule attaches 2.16 mm below the tip (Ablove 2.36, pass 1.58-3.14); brachialis reaches the ulna 11.1 mm
  (10.13, 6.93-13.33); median nerve-coronoid tip in extension 6.4 mm (Hackl 5.4, 2.8-8.0; was 10.5 FAIL).
  Changed, still PASS: median-tip at 90 deg 8.8 -> 5.5 (9.1, 4.5-13.7); median-anterior trochlea (M2) 7.3 -> 4.8 (4.8).
  Newly FAIL: mil_cap_med_flex: median nerve-capsule 3.2 mm straight but 0.8 mm at 90 deg (Miller: 2-4 -> 10).
  Still FAIL: mil_cap_med_90 2.6 -> 0.8 (Miller 10, 6-13); med_cor_diff -0.9 (Hackl +3.7: the gap should GROW with
  flexion). Both need flexion shapes (fix B).
- Overlaps (posed): capsule points inside the brachialis: extension 196, 90 deg 76, 140 deg 98 of ~10k (max 0.7 mm
  deep; atlas had ~14 % of the capsule inside, several mm). Median nerve inside the brachialis: 1 / 7 / 77 points.
  The atlas nerve already ran inside other structures; after the move: deep head of pronator teres 34 -> 56 points
  (1.5 -> 1.9 mm deep), ulnar artery 36 -> 51 (1.3 -> 1.6), superficial head of pronator teres 191 -> 177 (5.3 -> 3.6).
- Bone collisions (points newly > 1 mm in bone, check_rig): extension unchanged. Ligaments (mostly capsule): 90 deg
  89-108 -> 107-149, 140 deg 146-165 -> 298-355 (~3 % of the capsule), where the coronoid enters its fossa (the real
  capsule folds there: fix B). Brachialis at 140 deg 620 -> ~696.

## Ligament session (free papers only; nothing else in the rig changed)
- Built 4 bands between published footprints (tools/build_ligaments.py -> ligfoot.py, band.py), replacing the atlas
  'Ulnar collateral ligament' (one sheet that lay IN FRONT of the coronoid) and 'Radial collateral ligament':
  MCL anterior bundle (AB), MCL posterior bundle (PB), radial collateral ligament (RCL), LUCL (was missing).
  Sources: Camp 2018 + Bernholt 2020 (open full texts), Frangiamore 2018 (numbers via Labott 2018, open),
  Saengsirinavin 2022, Weber 2009, Fukai 2022 (abstracts), Ciccotti 2014 (open), Gray's (PB on the olecranon).
- Footprints (rig rest pose) + method of every point: data/ligaments.json. New landmarks: sublime tubercle (most
  medial point of the proximal ulna), supinator tubercle (= crest point 26.8 mm below the radiocapitellar joint line,
  Bernholt; the bone mesh has no visible bump), RC joint line (extension), trochlear margin.
- Placement (mm, extension + supination as in the papers): AB origin = medial epicondyle + 8.5 distal + 7.8 anterior;
  AB insertion from the articular margin 29.7 mm down the medial ulnar ridge, width 9.4 -> 3.2 (area 187.6 mm2);
  PB origin 5.4 posterior of the AB origin, insertion on the medial olecranon edge 16.4 +/- 1 from it; LUCL origin
  = lateral epicondyle + 7.1 ant + 9.8 distal + 2.4 medial, insertion = tubercle + 1.4 ant + 2.4 prox + 1.2 medial;
  RCL origin = lateral epicondyle + 6.6 ant + 5.6 distal + 1.6 medial, distal end on the annular ligament.
  Widths from footprint areas; thickness AB 4.8 (Ciccotti US), RCL/LUCL 4.8 (Fukai), PB 2.5 (PROVISIONAL, no source).
- Bands wrap over bone like a taut string from the ligament side; LUCL/RCL also clear the radial head in every
  rotation. No band vertex > 1 mm in bone in the 9 test poses, except PB at 140 deg (8 vertices, 1.6 mm).
  Lengths along the band: AB 50.0 mm origin -> distal tip (Farrow 51.7-53.9, via Labott), LUCL 51.5, RCL 19.3,
  PB 18.1. +8.7k triangles (scene 235.8k). Collision table: ligament counts fell (140 pronation 203 -> 165).
- Checks: 19 new rows (lig_*): 11 PASS, 4 FAIL, 4 INFO. Totals 79 rows: 41 PASS, 25 FAIL, 12 INFO, 1 OWNER
  (the 60 old rows unchanged: 30 / 21 / 8 / 1).
  PASS: AB origin-medial epicondyle 9.6 (Camp 11.7 +/- 1.4); AB length 22.1 -> 25.2 mm at 0 -> 90 deg (20.3 / 22.6),
  change +3.1 (CI 0.01-4.59); to the insertion centroid 33.3 -> 36.4, +3.1 (1.23-3.21); centroid 11.4 below the
  apex (7.6 +/- 2.4); lateral epicondyle 17.1 above the RC line (20.8); LUCL / RCL origins 8.8 / 12.0 above it (8.6 / 12.7).
  FAIL: AB origin-trochlear margin 18.6 (13.9 +/- 1.7; Camp does not say which margin point); sublime apex 1.1 mm
  from the cartilage (5.9 +/- 1.7; Weber: flush with the margin in 64%); PB 17.3 -> 21.7 mm, +4.3 (Camp -0.4,
  CI -1.5..2.3: isometric; Morrey & An 1985 found it lengthens).
  INFO (by construction): PB origin-AB origin 5.9; PB length 0 deg; LUCL insertion 24.6 below the RC line;
  atlas annular ligament centre 17.0 above the tubercle (Bernholt 17.3).
- Not built (TODO, need sources): MCL transverse bundle (no origin position in free text), accessory LCL.

## Session 4 follow-up 5 (owner answers to questions 9-11; nothing rebuilt, checks still 30 / 21 / 8 / 1)
- Q9 yes: Arrigoni rows measure the PIN (deep branch) only (kept; pin_rh_sup stays FAIL).
- Q10 info only: Arrigoni absolute mm stay INFO; no distended (arthroscopy) state in the VR. Order rows stay PASS/FAIL.
- Q11 yes: added to fix B targets (90 deg): median nerve >= 6 mm from the capsule (Miller; now 2.6), PIN crosses the
  radial head midline with rotation and moves AWAY from the radial head in supination (Arrigoni; now 10.0 / 6.6 /
  5.0 mm pro / neu / sup, midline sup -1.2), radial nerve not touching the capsule (Miller; now 0.0-0.8 mm in 2 of 5 grids).
- Merged to main (fast-forward).

## Session 4 follow-up 4 (owner PDFs: Arrigoni 2019, Miller 1995 → data/upload/, not committed; rig unchanged)
- Checks now 60 rows: 30 PASS, 21 FAIL, 8 INFO, 1 OWNER (was 25 / 16 / 5 / 1). New tools/check_miller.py.
- Arrigoni (full text): 90 deg, forearm hanging, ANTERIOR CAPSULE REMOVED + arthroscopic fluid, midline fixed in neutral;
  PIN-anterior radial head 8.4 ± 2.0 / 11.3 ± 3.4 / 15.7 ± 5.2 mm (pro / neutral / sup, n = 9), all pairs differ.
- Arrigoni rows now measure the PIN (deep branch) only. Before, the radial nerve TRUNK was averaged in: it does not turn
  (+3.4 mm lateral always) and gave the old 4.1 / 4.1 / 3.1 mm. PIN alone: midline pro -10.9 PASS, sup -1.2 FAIL
  (PIN moves 9.7 mm lateral pro→sup, but sits ~5 mm too medial, so it never crosses); distance 10.0 / 6.6 / 5.0 mm:
  order reversed (gets CLOSER in supination) → 3 order rows FAIL. Absolute mm = INFO (fluid + no capsule in the paper).
- Miller (full text, scan; OCR checked against its averages): slices perpendicular to the humerus, in-plane distances,
  left elbows = no saline. Model: 1 mm slices, median of the 5 possible 5 mm grids. At 90 deg, neutral:
  nerve-capsule ulnar 5.3 (0-6) PASS; median 2.6 (6-13) FAIL (1.0 mm from bone at +5 mm: corner cut, as Hackl 90 deg);
  radial 10.1 (5-10) FAIL by 0.1 — but 2 of 5 grids give 0.0-0.8 mm: the nerve touches the capsule at +11/+12 mm,
  in front of the radial head (all 6 paper elbows ≥ 5 mm). Radial closer than median FAIL. Nerve-bone rows PASS
  (paper level unknown: PASS if some capsule-level slice is in range). Extension (1 pair, INFO): radial 0.6 (3-4),
  median 1.9 (2-4), ulnar 5.2 (2-3). Flexion moves radial (+9.5) and median (+0.6 mm; paper ~7) off the capsule PASS.
- Paper notes: Miller text says saline adds 6 mm (radial) / 1 mm (ulnar) to nerve-bone; its Table I gives 11 / 3.7.

## Session 4 follow-up 3 (owner: fix E yes, Hackl M3/R3 = 3-D distance, merge to main yes)
- Fix E applied: tools/rig_weights.py PIN_RAMP H1 120 -> 400 mm (L0 0.3, H0 10 kept): PIN turns ~30% with the
  radius at the radial head, ~35% at 70 mm. Supinator NOT moved with it. Rerun: build_rig -> opensim_axes ->
  check_rig -> check -> sections. Result 25 PASS, 16 FAIL, 5 INFO, 1 OWNER (was 22 / 19).
- Now PASS: Calfee pronation crossing 43.0 mm (31-74), shifts sup->pro 18.6 / sup->neu 6.0 / neu->pro 12.6 mm;
  Kamineni pro 1.07, neutral 1.01 TED. Calfee sup 24.5, neutral 30.4 PASS; Arrigoni midline -1.4 / +1.9 mm PASS;
  PIN keeps its place in the supinator 0.82 / 0.82 PASS.
- Still FAIL: Kamineni sup 0.97 (0.5-0.9); Arrigoni PIN-radial head sup 3.1 < neutral 4.1 / pro 4.1 mm;
  PIN in supinator 62 mm (21-53; open question 8); Hackl rows (median-coronoid ext + changes, all 90 deg axial
  rows, radial-anterior rows) = fix C (ligament session) and fix B (corrective shapes).
- Hackl M3/R3: 3-D distance stays (owner), sagittal-view distance stays in the notes only.

## Session 4 follow-up 2 (owner PDFs: Calfee 2011, Hackl 2015 → data/upload/, not committed)
- Checks rewritten to the papers' methods: 47 rows → 22 PASS, 19 FAIL, 5 INFO, 1 OWNER (rig unchanged).
  Code split: tools/check_pin.py (PIN measures), check.py (Hackl + table), check_geom.py (ROT, NERVES, slice_mesh).
- Calfee (90°, fixed lateral view, radial length 239 mm): sup 24.4 mm (17-45) PASS, neutral 31.4 (25-62) PASS,
  pronation no crossing FAIL (PIN stays in front of the axis in the lateral view). Supinator exit 71.5 (38-78) PASS,
  PIN inside supinator 61 mm straight (21-53) FAIL (model enters at 14 mm, paper ≈ 21 mm), keeps place 0.95 / 0.82 PASS.
- Hackl (axial view through the motion axis; Table 1 ± 2 SD): extension fine (median 16% of trochlea, M2 7.3 mm;
  radial 66% of capitellum; R2 9.6 mm (1.9-9.1) FAIL). At 90° NEITHER nerve reaches that slice: median stays 9 mm,
  radial 15 mm above it (they cut the corner) → all 90° axial rows FAIL = targets for fix B. Widths 16.0 / 27.2 mm
  (paper 16.1 / 26.6). M3/R3 = 3-D distance; note gives the sagittal-view distance too (median ext 9.7: fix C stays).
- Proposed fix E (dry run; APPLIED in follow-up 3): PIN turns ~1/3 with the radius through the supinator (PIN_RAMP H1
  120 → 400 mm: 30% at radial head, 35% at 70 mm). Result 25 PASS: Calfee pro 42.2, shifts 17.8 / 5.9 / 11.9 all PASS;
  Kamineni pro 1.07, neutral 1.00 PASS; Arrigoni PASS; PIN keeps place 0.82 / 0.82. Moving the supinator with it
  doubled supinator-radius overlap (21 → 42 vertices) → not proposed.

## Session 4 follow-up (owner: A yes, B yes, C yes, merge to main yes)
- Fix A applied (tools/rig_weights.py PIN_RAMP; build_rig.py passes the atlas rotation axis): both PIN strands turn
  with the radius 30% at the radial head → 100% from 120 mm below (weights ulna/radius → rot1-5 twist joints).
  Rerun: build_rig → opensim_axes → check_rig (collision table unchanged) → check: 19 PASS, 10 FAIL, 5 INFO, 1 OWNER.
  Now PASS: PIN line pronation 1.23 TED, neutral 1.03, order; PIN still medial/lateral of radial head midline
  (-1.4 / +1.9 mm). Supination 0.97 TED (0.5-0.9) still FAIL (atlas course; strands now blend the ulna/radius scan
  moves, ~1-2 mm). Calfee (bone-fixed view) now sup 64.6, neutral 37.6 PASS, pronation 24.8 FAIL: more proximal in
  pronation, the paper says more distal → the view question (4) decides these rows.
- Fix B: corrective shapes after Session 5 will include median/radial nerve targets (Hackl 90 deg values).
- Fix C moved to the ligament session (owner): the atlas capsule (~5 mm) and an ulnar collateral ligament sheet
  (~7 mm) lie between the coronoid tip and the median nerve (10.7 mm); brachialis only 1.5-4.1 mm. Rebuild capsule
  + MCL there from sources, then place the nerve 5.4 mm from the tip with the right layers.


## Done (Session 4) — after build_rig.py: `python3 -I tools/check.py` (~1 s), `python3 -I tools/sections.py` (~1 s)
- data/checks.json: 35 rows for the 5 SPEC checks (+ order / change rows). Each row: pose, measure, pass range, unit,
  source, how, assumption. Output: table in data/raw/check_report.txt, data/check_results.json.
- Result before fix A: 16 PASS, 13 FAIL, 5 INFO, 1 OWNER (look at data/raw/sections_90.svg).
- Decisions: PIN = Z-Anatomy 'Deep branch of radial nerve' (passes through the supinator; its 'Posterior interosseous
  nerve' object starts 27 mm below the radial head centre and runs deeper: shown in notes only). Poses: pronation -80,
  neutral 0, supination +85. Extension where a paper gives no flexion; 90 deg for arthroscopy (Arrigoni). Pass range =
  paper range or mean ± 2 SD; change rows = paper 95% CI. mm distances scaled by TED 64.74 / 63.59 (Kamineni mean) = 0.982.
  Calfee radial-length scale = TODO (1.0). Epicondyle-styloid line = taut string on the muscle surface (paper method).
  Nerve "at the joint" = its centre-line point closest to the flexion axis. Rotation rows: 2 mm limit (my choice).

## Findings
1. PIN on epicondyle-styloid line (Kamineni 2017): sup 0.92 TED (0.72; 0.5-0.9) FAIL; neutral 1.49 (0.84) FAIL;
   pronation no crossing FAIL. Cause: the rig turns the PIN 100% with the radius right from the radial head.
   Dry run (not saved): PIN turns 30% at the radial head → 100% at 120 mm: pro 1.11, neutral 0.98 PASS, order PASS,
   sup 0.92 (atlas course), Arrigoni midline still PASS.
2. Calfee 2011, supination: PIN crosses the radius mid-axis at 64.6 mm (32; 17-45) FAIL (Z-A deeper PIN object 52 mm):
   the atlas nerve reaches the dorsal radius ~2-3 cm too distal. Neutral/pronation rows depend on the paper's view
   (bone-fixed vs surgeon-fixed); neither gives "more distal in pronation": need the PDF.
3. Hackl 2015: median nerve-coronoid tip ext 10.5 mm (5.4 ± 1.3) FAIL, 90 deg 8.8 (9.1) PASS, change -1.7 (+3.7) FAIL.
   Radial nerve-anterior radial head ext 5.5 (4.7) PASS, 90 deg 4.0 (7.7) PASS, change -1.5 (+3.0) FAIL.
   Radial nerve % capitellar width ext 72 (68) and 90 deg 72 (91) PASS, medial shift 0 (+23) FAIL: skinning about the
   flexion axis can never move a point sideways. Median nerve medial quarter (8%) PASS. Rotation moves neither nerve at
   the joint (0 mm) PASS (true by rig design).
4. Arrigoni 2019: PIN medial of radial head midline in pronation (-0.8 mm), lateral in supination (+1.8) PASS;
   PIN-radial head distance largest in supination: sup 3.1, neutral 4.1, pro 4.1 mm FAIL.
5. Sections at 90 deg (data/raw/sections_90.txt): median nerve 1.0 mm from bone at +5 mm, ulnar 2.9 mm (cubital tunnel).

## Proposed fixes (Session 4; status in the follow-up section above)
A. PIN rotation ramp in rig_weights.py (30% at radial head → 100% at 120 mm), parameters fitted to Kamineni + Arrigoni.
B. Flexion corrective shapes (planned after Session 5) also for median/radial nerves: targets Hackl 90 deg values.
   + owner follow-up 5: median >= 6 mm from capsule; PIN crosses radial head midline and moves away in supination;
   radial nerve off the capsule (>= 5 mm, Miller Table II). Re-run the Miller and Arrigoni rows after.
C. Median nerve rest course ~5 mm closer to the coronoid in extension (Hackl); check brachialis thickness first.
D. Calfee: settle the view from the PDF; then re-route the deep branch in the supinator only with a source.

## Open questions for the owner
4-13, 16-22, 24 answered (see the sections above). Still open:
25. 90 deg axial rows (Hackl CORR 'axial view through the motion axis'): the paper's slice is a thin CT cut through the axis;
    at 90 deg the model's ulna fills that slice in front of the trochlea, so no nerve can reach it. Keep these rows as FAIL, or
    change them to measure at the level of the coronoid tip (my suggestion)?
26. Unlu pins: I put the anterolateral pin on the forearm and the superomedial pin on the arm (skin entry). Radial nerve - ALP pin is
    12.5 mm in extension (paper 2.0): the pin direction may be wrong. Send Unlu Figure 2 if you can check the pin direction.
27. PIN course (Hackl Injury D2 / B2: model 14 mm too proximal) can now be re-routed with these numbers + Calfee. Do it (next session)?
28. Merge the fix B branch to main for the Quest test? (the site shows main only). Then test: flex 0 -> 90 -> 140 with the nerves on.
29. More papers (docs/SOURCES.md): Thoreux 2006 (capsule), Gelberman 1998 (ulnar nerve), Wright 1996. Biceps tendon line: An 1981 / Mazzocca 2007.
23 (LATER, owner): hand tracking (grab with bare hands).
8. PIN enters the supinator 14 mm below the RC joint in the atlas (Calfee implies ~21 mm): fix only with a source.
14. PB lengthens 4.3 mm from 0 to 90 deg (Camp: isometric; Morrey & An: lengthens). Keep it, or upload a paper with
    the PB origin position (Morrey & An 1985, or Camp 2018 Fig. 3)? Same for the transverse bundle.
15. Accessory LCL: upload Barnes 2018 or Martin 1958 (PDF) if you want it built.
19 (LATER, owner): capsule thickness is the atlas 0.5 mm; Shimura 2016 / Nimura 2024 give 1.7-2.6 mm at the tip.
    Thickening it pushes the brachialis and nerve ~1-2 mm forward (median-tip extension ~7.5-8.5, FAIL edge 8.0).

## Next
- Owner: answer 25-29; test the fix B shapes (desktop: Move tab, flexion slider 0 -> 140 with Layers: nerves + bones; Quest after merge).
- Session 6 (SPEC): Quest performance and labels (fps with the shapes, landmark labels, faster picking if needed).
- Later: PIN re-routing (27), tendon lines for muscles (Murray rows), ulnar nerve slide (Gelberman/Wright), rotation shapes (pronated 90 deg collisions).
- Session 6 (SPEC): Quest performance and labels (landmark labels, fps on the Quest, faster picking if needed), then
  corrective shapes (fix B: capsule folding in deep flexion, median nerve away from the
  capsule at 90 deg (Miller 10 mm; now 0.8), Hackl 90 deg rows). Keep the 4.6 mm nerve move (owner 18).
- Later (owner 19): thicker capsule near the coronoid tip (1.7-2.6 mm).
