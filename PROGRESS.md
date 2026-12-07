# PROGRESS (updated 2026-12-07, Session 1 done)

## Done (Session 1)
- SPEC.md, CLAUDE.md, CREDITS.md, .gitignore. Z-Anatomy.zip → data/raw/zblend/Z-Anatomy/Startup.blend; bpy 5.3.0 (Python 3.13) works headless.
- tools/zdump.py (all 5,520 atlas objects → data/raw/z_objects.tsv, ~1 min) + tools/inventory.py + data/needed.json → INVENTORY.md.
- Crop band (atlas metres, Z up): mid-humerus z 1.246 → mid-radius z 0.975. Humerus.r z 1.087–1.405, Radius.r 0.856–1.093, Ulna.r 0.856–1.111.

## Inventory result (44 needed items)
- OK 25: annular lig., anconeus, brachioradialis, ECRL, ECRB, EDC, supinator, pronator teres (2 heads), palmaris, FDP; all 9 nerves (PIN = "Deep branch of radial nerve" + "Posterior interosseous nerve of forearm"); brachial/radial/ulnar arteries; cephalic, basilic, median cubital veins.
- COARSE 12 (mean edge in crop): humerus 4.6 mm, radius 7.8, ulna 5.9; capsule 4.4; RCL 4.6 (96 tris); biceps, brachialis, triceps, ECU, FCR, FDS, FCU 6–8 mm.
- PARTIAL 3: MCL anterior/posterior/transverse = one object "Ulnar collateral ligament" (152 tris).
- MISSING 4: LUCL, accessory LCL, bicipital aponeurosis (not inside the biceps mesh), radial recurrent artery.
- Needed structures in crop: 79,233 triangles (+33 other limb objects, 40,127) → well under 500k.
- BodyParts3D right bones: humerus 16,268 tris (edge 2.0 mm), radius 2,804 (3.6), ulna 3,592 (3.2); no elbow ligaments there.
- Extra atlas items that may help: footprints (.or/.er) for elbow muscles, common flexor/extensor origins, quadrate lig., oblique cord, interosseous membrane, recurrent interosseous a., ulnar recurrent a., collateral arteries, bursae.

## Next (Session 2)
- Landmarks → data/landmarks.json; crop; export grouped .glb files (meshopt) in models/; build data/structures.json.

## Open questions for the owner
1. Swap the 3 coarse bones for BodyParts3D bones (fit onto atlas bones, keep atlas bone if mean error > 1.5 mm), as in the hand/shoulder repos?
2. Smooth coarse muscles/capsule with one subdivision level (shape change ≤ 0.3 mm)?
3. Missing/partial items (LUCL, accessory LCL, 3 MCL bundles, bicipital aponeurosis, radial recurrent a.): which sources for attachment points? Build in Session 2 or a separate session?
4. Licence note: the BodyParts3D mirror says CC BY-SA 2.1 Japan (hand/shoulder repos say CC BY 4.0). Repo stays CC BY-SA 4.0.
