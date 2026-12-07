# PROGRESS (updated 2026-12-07, ligament session done; fix C measured, waiting for the owner)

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

## Fix C (measured, NOT applied: owner decision needed, question 16)
- With the atlas UCL sheet gone, the line coronoid tip -> median nerve (extension, 10.7 mm to the nerve centre)
  crosses: brachialis 1.5-4.1 mm, capsule 4.9-5.4 mm, then ~4 mm of empty space. At 90 deg: 8.9 mm, brachialis only.
- Wrong layer order in the atlas: brachialis reaches the ulna 5.2 mm from the coronoid tip, the capsule 8.2 mm.
  Papers: capsule 2.36 +/- 0.39 mm below the tip (Ablove 2006, histology, n = 8), 5.9 (Weber 2009), ~5-6 incl.
  cartilage (Shimura 2016 / Nimura 2024, n = 17); brachialis 10.13 +/- 1.6 (Ablove), 12.1 (Weber). Capsule
  thickness at the tip 1.7 / 2.6 mm (Shimura, 2 samples); anterior humeroradial capsule 1.3 +/- 0.4 (Fukai).
- Dry run (not saved): median nerve 2 / 4 mm towards the tip (smooth, 15 mm wide): Hackl extension 10.5 -> 8.7 / 7.0
  (5.4, pass 2.8-8.0), 90 deg 8.8 -> 7.2 / 5.8 (9.1, pass 4.5-13.7), Miller rows unchanged. 4 mm touches the capsule.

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
4-11 answered (see the follow-up sections). 8 still open: PIN enters the supinator 14 mm below the RC joint in the
atlas (Calfee implies ~21 mm): fix only with a source (TODO).
12. Camp 2018 says "AB origin 5.4 mm from the centre of the PB INSERTION"; I read it as PB ORIGIN (the PB insertion is
    16 mm away on the olecranon). OK?
13. Frangiamore (via Labott): "7.8 mm lateral (anterior)" to the medial epicondyle: used as ANTERIOR. OK?
14. PB lengthens 4.3 mm from 0 to 90 deg (Camp: isometric; Morrey & An: lengthens). Keep it, or can you upload a
    paper with the PB origin position (Morrey & An 1985, or Camp 2018 Fig. 3)? Same for the transverse bundle.
15. Accessory LCL: upload Barnes 2018 or Martin 1958 (PDF) if you want it built.
16. Fix C: A) next session rebuild the capsule near the coronoid (attach it X mm below the tip, deep to the
    brachialis), move the brachialis insertion edge down to ~10-12 mm, then move the median nerve towards the tip;
    B) only move the nerve now (3.5 mm); C) wait and do it with fix B (flexion shapes). If A: which capsule number,
    Ablove 2.4 mm (histology) or Weber 5.9 / Shimura ~5 mm?
17. Merge this session to main?

## Next
- Owner answers 12-17 -> fix C; then Session 5 (VR viewer), then corrective shapes (fix B).
