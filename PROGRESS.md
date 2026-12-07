# PROGRESS (updated 2026-12-07, Session 4 + follow-up done)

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
C. Median nerve rest course ~5 mm closer to the coronoid in extension (Hackl); check brachialis thickness first.
D. Calfee: settle the view from the PDF; then re-route the deep branch in the supinator only with a source.

## Open questions for the owner
4 Calfee view: dorsal midline of the bone (turns with it) or the surgeon's fixed view?
5 Please put PDFs in data/upload/: Calfee 2011, Hackl 2015, Arrigoni 2019, Miller 1995.

## Next
- Ligament session (free papers only) incl. fix C (capsule + MCL near the coronoid, then median nerve), then
  Session 5 (VR viewer), then corrective shapes (incl. fix B).
