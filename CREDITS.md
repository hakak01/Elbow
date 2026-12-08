# Credits and licence

- **Z-Anatomy** — https://github.com/Z-Anatomy/The-blend — Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0).
- **BodyParts3D, © The Database Center for Life Science** — the source of Z-Anatomy's meshes (and of any bone meshes taken directly from it). Licensed CC Attribution-Share Alike 2.1 Japan (as stated by the mirror https://github.com/Kevin-Mattheus-Moerman/BodyParts3D; http://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html).
  Mitsuhashi N, Fujieda K, Tamura T, Kawamoto S, Takagi T, Okubo K. BodyParts3D: 3D structure database for anatomical concepts. Nucleic Acids Res. 2009;37(Database issue):D782–5.

The 3D models in this repository (`models/`) are derived from the above and are licensed **CC BY-SA 4.0**.
Structures built by this project (marked approximate) are also CC BY-SA 4.0; their attachment-point sources are listed in data/structures.json.

## Joint axis cross-check (numbers only, no files redistributed)
- Holzbaur KR, Murray WM, Delp SL. A model of the upper extremity for simulating musculoskeletal surgery and analyzing
  neuromuscular control. Ann Biomed Eng 2005;33(6):829–840. Axis values read from two public copies: OpenSim
  `arm26.osim` + bone meshes (github.com/opensim-org/opensim-models, CC BY 3.0, "adapted from a model originally created
  by Kate Holzbaur") and MyoArm `myoarm_r_chain.xml` (github.com/MyoHub/myo_sim, Apache-2.0, converted from MoBL-ARMS).
  Used only to compute the comparison numbers in data/rig.json (`opensim_check`).

## Viewer
- three.js (MIT licence, https://threejs.org), loaded from the jsDelivr CDN at run time; not stored in this repo.
- Viewer code adapted from the owner's Shoul3er-vr repo (panel, menu, WebXR, anatomy registry, skin preparation).
