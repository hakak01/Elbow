# SPEC — Right elbow anatomy simulator for Meta Quest 3 (Version 1)

Owner: orthopaedic surgeon, no programming experience. Explain in short, simple English. Ask before any big choice.

## Goal
A realistic, anatomically accurate 3D model of the RIGHT elbow, viewed and moved in VR on Meta Quest 3 (WebXR in the Quest browser), hosted on GitHub Pages from this repo. Accuracy matters most at 90° elbow flexion in full pronation, neutral and full supination.
Later versions (NOT now): ligament injuries, then surgical approaches. Design the data so these can be added later without rewriting code.
If the shoulder-arm (Shoul3er-vr) or hand-wrist (Han-vr) repos are attached, reuse their viewer/loader code instead of writing new code.

## Version 1 scope (only this)
1. Anatomy: real atlas meshes, cropped from mid-arm to mid-forearm.
2. Joint rig: elbow flexion 0–140° and forearm rotation (full pronation to full supination); soft tissues move with the correct bones.
3. Accuracy checks: a script that measures the model against published values and prints PASS/FAIL.
4. VR viewer for Quest 3 from day one, with a desktop fallback for testing.

## Anatomy source
- Z-Anatomy Blender atlas (github.com/Z-Anatomy/The-blend), derived from BodyParts3D. Licence CC BY-SA 4.0. CREDITS.md credits "BodyParts3D, Database Center for Life Science" and Z-Anatomy; keep the same licence.
- RIGHT-side structures only.
- Process with Blender headless (pip install bpy). If the download or bpy fails: stop, tell the owner, and give a script to run in Blender on a Windows laptop.
- Before cropping, save landmarks from the full bones into data/landmarks.json: epicondyles, capitellum and trochlea centres, radial head centre, ulnar head centre, radial styloid, coronoid tip, radial tuberosity.
- Export each structure as its own compressed .glb (meshopt or Draco) in /models, grouped: bones, ligaments+capsule, muscles+tendons, nerves, vessels. Whole scene under ~500k triangles (Quest 3 at 72 fps).

## Structures needed
Report which exist in the atlas (with triangle counts) and which are missing or too coarse (see INVENTORY.md).
- Bones: distal humerus, proximal radius, proximal ulna.
- Ligaments: joint capsule; MCL anterior, posterior and transverse bundles; radial collateral ligament; lateral ulnar collateral ligament (LUCL); annular ligament; accessory lateral collateral ligament.
- Muscles/tendons: biceps + bicipital aponeurosis, brachialis, triceps, anconeus, brachioradialis, ECRL, ECRB, EDC, ECU, supinator, pronator teres, FCR, palmaris longus, FDS, FCU, FDP (proximal parts).
- Nerves: radial, PIN, superficial radial, median, AIN, ulnar, lateral, medial and posterior antebrachial cutaneous.
- Vessels: brachial, radial and ulnar arteries, radial recurrent artery (leash of Henry), cephalic, basilic and median cubital veins.
- Missing or too-coarse structures: build later as simple bands or tubes between published attachment points. Every attachment point needs a source (textbook or journal). If unsure, write TODO and ask. Never guess anatomy.

## Joint rig
- Humerus fixed.
- Flexion axis: fit circles/spheres to the capitellum and trochlea surfaces; the axis passes through their centres. Ulna and radius flex about it.
- Rotation axis: radial head centre → ulnar head centre (from landmarks.json). The radius rotates about it.
- Find the atlas's starting flexion and rotation; set that as the zero pose.
- Cross-check both axes against the Holzbaur 2005 OpenSim upper-extremity model (Ann Biomed Eng 33:829–840; simtk.org/home/up-ext-model). Report the angle difference.
- Each soft tissue follows the bone it really moves with: PIN and supinator with the radius; median and radial nerves at joint level with the humerus; ulnar nerve in the cubital tunnel with the medial epicondyle; muscles weighted by origin and insertion; ligaments as bands that stretch between origin and insertion; nerves and vessels as spline tubes with control points tied to nearby bones. Nothing may pass through bone (collision check).

## Accuracy checks (data/checks.json + tools/check.py)
Each entry: structure, landmark, pose, expected value, tolerance, source. Scale distances to model size (transepicondylar distance or radial length) before comparing.
1. PIN crossing point on the line lateral epicondyle → radial styloid; distance from lateral epicondyle = 1.00 × transepicondylar distance in pronation, 0.84 in neutral, 0.72 in supination (World J Orthop 2017;8(4):310–316, doi 10.5312/wjo.v8.i4.310).
2. PIN lies medial to the radial head midline in full pronation and lateral to it in full supination (PMID 30392934).
3. Median nerve to coronoid tip: 5.4 ± 1.3 mm in extension, 9.1 ± 2.3 mm at 90° flexion. Forearm rotation does not move the median or radial nerve at joint level. Flexion moves the radial nerve medially (Clin Orthop Relat Res 2015, doi 10.1007/s11999-015-4442-3).
4. Supination: radiocapitellar joint → point where the PIN crosses the mid-axis of the radius = 3.2 cm (range 1.7–4.5), scaled by radial length (Calfee et al., J Bone Joint Surg Am 2011;93(1):81–90, doi 10.2106/JBJS.I.01242). Find the pronation and neutral values in the paper; if not accessible, mark TODO.
5. Qualitative: cross-sections at 90° flexion compared with Miller, Jobe & Wright 1995, "Neuroanatomy in elbow arthroscopy" (5 mm slices of elbows frozen at 90°).
Output: one short table — check, pose, model value, expected, PASS/FAIL. If a check fails, propose a fix and ask before changing the rig.

## VR viewer (Quest 3, WebXR)
- three.js from a CDN with an import map; no build step. index.html at repo root for GitHub Pages.
- Enter VR button; Exit VR button inside VR.
- Controllers: grab to move/rotate the model; two hands to scale.
- Floating panel: flexion slider, rotation slider, presets (90° + full pronation / neutral / full supination; full extension), layer toggles (bones, ligaments, muscles, nerves, vessels), ghost slider per layer, cutting plane on/off.
- Point at a structure to show its name.
- Colours: bone ivory, muscle red, tendon white, nerve yellow, artery red, vein blue.
- Desktop fallback: mouse orbit with the same panel.

## Files
SPEC.md, CLAUDE.md (rules + file map), PROGRESS.md, CREDITS.md, INVENTORY.md, /tools (Python), /models (.glb), /data (structures.json, landmarks.json, checks.json, needed.json), /src (viewer JS), index.html.

## Sessions (one per session; stop after each)
1. Create SPEC.md, CLAUDE.md, PROGRESS.md, CREDITS.md. Download Z-Anatomy, run an inventory script, print which needed right-side structures exist (with triangle counts) and which are missing.
2. Save landmarks, crop and export .glb files, build structures.json.
3. Joint rig + axis check against OpenSim.
4. Accuracy checks; fix failures only with owner approval.
5. Quest 3 VR viewer + desktop fallback; publish on GitHub Pages.
6. Polish: Quest performance and labels.
