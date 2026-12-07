# PROGRESS (updated 2026-12-07, Session 2 done)

## Done (Session 2) — run: `python3 -I tools/build_models.py` (~35 s; also rebuilds data/raw/models_raw/*.glb)
- Owner answers: Q1 yes (BodyParts3D bones), Q2 yes (smoothing), merge to main yes. Q3 sources → docs/SOURCES.md.
- Bones swapped to BodyParts3D, ICP-fitted to the atlas bones: humerus mean 1.21 mm (max 3.45), radius 0.94 (3.97),
  ulna 0.75 (4.30); all under the 1.5 mm limit. Cartilage areas copied from the atlas.
- data/landmarks.json (full bones, before crop; model frame x, y up, z anterior): 11 points + method + checks.
  Transepicondylar 64.7 mm; capitellum sphere r 10.8 mm (fit error 0.21); trochlear groove r 8.5; capitellum–trochlea
  centres 21.8 mm, that line is 0.6° from the epicondyle line; radial head r 10.96 mm; ulnar head sphere r 8.1 (0.85);
  olecranon–coronoid tips 32.3 mm; rotation axis 20.8° from the humeral shaft.
- Crop: model y 0.9748–1.2458 (mid-radius → mid-humerus); cut ends closed with flat caps (not fascia/septa/membrane).
- Smoothed (one Loop level, ≤ 0.30 mm): biceps ×2, brachialis, triceps ×3, ECU ×2, FCR, FDS ×2, FCU ×2, capsule, RCL, UCL.
- models/ (meshopt, valid): bones 3, ligaments 7, muscles 33, nerves 18, vessels 19, attachments 23 (muscle footprints,
  hidden) = 103 structures, 227,779 triangles, 1.65 MB. Extras beyond SPEC kept (recurrent/collateral arteries, veins,
  APL/EDM/EPL/FPL, bursae, fascia hidden by default). data/structures.json: 103 + 4 missing entries.

## Findings
- Atlas forearm bones sit low: vs the original BodyParts3D scan the radius is 5.9 mm and the ulna 4.1 mm further from
  the humerus (rotations < 1°). Radial head–capitellum bone gap: atlas 9.6 mm, BodyParts3D scan 4.2 mm. Fovea sphere
  centre is 8.7 mm from the capitellum centre. Atlas soft tissues follow the atlas bones (annular lig. median 1.0 mm
  from the radius), so Session 2 keeps the atlas positions.
- Radial tuberosity = apex (most prominent point, faces anterior, 31 mm below head centre); atlas biceps footprint
  centroid is 13.5 mm away on its ulnar side. Brachialis footprint starts 19 mm distal to the coronoid tip.

## Next
- Session 3: joint rig + axis check against OpenSim (Holzbaur 2005), using data/landmarks.json.
- Ligament session (owner decides when): build LUCL, accessory LCL, MCL bundles, bicipital aponeurosis, radial
  recurrent a. from docs/SOURCES.md; owner uploads paywalled PDFs to data/upload/.

## Open questions for the owner
1. Forearm bones 4–6 mm too low in the atlas: move radius + ulna to the scan position in Session 3, with the soft
   tissues following through the rig (recommended), or keep the atlas position?
2. Which paywalled papers from docs/SOURCES.md can you upload, and build the ligaments before or after Session 3?
3. Licence: BodyParts3D mirror says CC BY-SA 2.1 Japan; hand/shoulder repos say CC BY 4.0 (fix there if you agree).
