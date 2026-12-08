# Sources for the missing / partial structures (answer to Session 2, question 3)

All checked in PubMed on 2026-12-07. **Open** = free full text (PubMed Central); Claude can read it directly.
**Owner** = paywalled: download the PDF through your hospital/university library and put it in `data/upload/`
(git-ignored, never committed: the PDFs are copyrighted; only the numbers we use are written into data/*.json).

| Structure | Main source (what it gives) | Access |
|---|---|---|
| LUCL | Camp CL et al. J Shoulder Elbow Surg 2019;28(4):665–670. PMID 30527739, doi 10.1016/j.jse.2018.09.019. CT-digitised, 10 elbows: origin centre 10.7 mm distal to lateral epicondyle, 8.2 mm from capitellar margin; insertion centre 3.3 mm distal to supinator-crest apex; footprint areas 26.0 / 22.9 mm². Also RCL and annular ligament. | Owner |
| LUCL, RCL (check) | Bernholt DL et al. Orthop J Sports Med 2020;8(10):2325967120961373. PMID 33195726, PMC7607793, doi 10.1177/2325967120961373. LUCL humeral footprint 7.1 mm anterior / 9.8 mm distal to lateral epicondyle; ulnar centre 1.4 mm anterior / 2.4 mm proximal to supinator tubercle. | Open |
| LUCL (classic) | Cohen MS, Hastings H. J Bone Joint Surg Am 1997;79(2):225–233. PMID 9052544. Olsen BS et al. J Shoulder Elbow Surg 1996;5(2):103–112. PMID 8742873. Imatani J et al. J Shoulder Elbow Surg 1999;8(6):625–627. PMID 10633901. | Owner |
| Accessory LCL | Martin BF. J Anat 1958;92(3):473–482. PMID 13563324, PMC1245018 (classic description). Barnes JW et al. "The annular ligament – revisited." J Shoulder Elbow Surg 2018;27(1):e16–e19. PMID 28993111, doi 10.1016/j.jse.2017.07.031 (19 elbows; band widths 3.6–3.9 mm). | Martin: Open. Barnes: Owner |
| MCL anterior, posterior, transverse bundles | Camp CL et al. Orthop J Sports Med 2018;6(3):2325967118762751. PMID 29637082, PMC5888833, doi 10.1177/2325967118762751. All 3 bundles, CT-digitised footprints (AB insertion 29.7 mm long, 187.6 mm²; PB, TL areas). | Open |
| MCL anterior bundle (check) | Frangiamore SJ et al. Am J Sports Med 2018;46(3):687–694. PMID 29266961, doi 10.1177/0363546517743749 (AB 8.5 mm distal, 7.8 mm lateral to medial epicondyle; 1.5 mm distal to sublime tubercle). Dugas JR et al. J Shoulder Elbow Surg 2007;16(5):657–660. PMID 17583541, doi 10.1016/j.jse.2006.11.009. Saengsirinavin P et al. Indian J Orthop 2022;56(8):1417–1423. PMID 35928665, PMC9283635 (56 elbows, AB width 6.2 mm). | Frangiamore, Dugas: Owner. Saengsirinavin: Open |
| MCL (review / classic) | Labott JR et al. World J Orthop 2018;9(6):78–84. PMID 29984194, PMC6033709. Morrey BF, An KN. Clin Orthop Relat Res 1985;(201):84–90. PMID 4064425. | Labott: Open. Morrey: Owner |
| Bicipital aponeurosis | Eames MH et al. J Bone Joint Surg Am 2007;89(5):1044–1049. PMID 17473142, doi 10.2106/JBJS.D.02992 (3 layers, wraps the ulnar flexors). Snoeck O et al. Surg Radiol Anat 2014;36(7):713–719. PMID 24414231, doi 10.1007/s00276-013-1254-6 (50 cadavers). Caetano EB et al. Rev Bras Ortop 2018;53(1):75–81. PMID 29367910, PMC5771790 (length 4.5–6.2 cm, width 0.5–2.6 cm). Blasi M et al. Skeletal Radiol 2019;48(3):395–404. PMID 30187110, doi 10.1007/s00256-018-3043-0 (width 11.2 mm, thickness 0.85 mm). | Caetano: Open. Others: Owner |
| Radial recurrent artery (leash of Henry) | Zeltser DW, Strauch RJ. J Shoulder Elbow Surg 2016;25(2):283–288. PMID 26620279, doi 10.1016/j.jse.2015.08.042 (17 arms: crosses volar to the biceps tendon 4 mm proximal and 15.4 mm volar to the tuberosity). Yamaguchi K et al. J Bone Joint Surg Am 1997;79(11):1653–1662. PMID 9384425, doi 10.2106/00004623-199711000-00007 (lateral arcade: joins the radial collateral a.). | Owner |
| Textbooks (to settle conflicts) | Morrey's The Elbow and Its Disorders, 5th ed. (Elsevier 2018), anatomy chapter. Gray's Anatomy, 42nd ed. (Elsevier 2020), elbow and cubital fossa. | Owner |

## Used in the ligament session (2026-12-07; free texts only; numbers in data/ligaments.json, tools/ligfoot.py)
Built: MCL anterior + posterior bundles (Camp 2018, Frangiamore via Labott, Saengsirinavin abstract, Weber abstract),
RCL + LUCL (Bernholt 2020). Thickness: Ciccotti MG et al. Am J Sports Med 2014;42(3):544-551, PMC4131844 (AB 4.82 mm,
ultrasound, non-dominant arms); Fukai A et al. J Bone Joint Surg Am 2022;104(15):1370-1379, PMID 35594488 (abstract:
lateral capsulo-aponeurotic membrane 4.8 +/- 1.2 mm, anterior / posterior humeroradial capsule 1.3 / 2.5 mm).
Not built (no free source with positions): MCL transverse bundle, accessory LCL. Camp 2019 (LUCL/RCL, owner PDF)
would allow a CT-based cross-check of the Bernholt footprints.

Fix C sources (capsule and brachialis on the coronoid). Option A APPLIED 2026-12-08 with the owner's choice, Ablove
(tools/fix_coronoid.py, data/fix_coronoid.json; check rows cap_cor_ab, bra_cor_ab in data/checks.json). Weber,
Shimura/Nimura and Omid were not used for positions (alternatives in the check notes):
| Item | Source | Access |
|---|---|---|
| Capsule 2.36 +/- 0.39 mm, brachialis 10.13 +/- 1.6 mm below the coronoid tip (histology, n = 8) | Ablove RH et al. Clin Orthop Relat Res 2006;449:259-261. PMID 16672900, doi 10.1097/01.blo.0000218729.59838.bc | abstract |
| Capsule 5.9 mm, brachialis 12.1 mm below the tip; AB flush with the margin in 63.6% | Weber MF et al. Skeletal Radiol 2009;38(1):61-67. PMID 18704400, doi 10.1007/s00256-008-0556-y | abstract |
| Capsule attachment ~5-6 mm below the tip (incl. 2 mm cartilage), 6 / 12 mm long; capsule 1.7 / 2.6 mm thick at the tip | Shimura H et al. J Shoulder Elbow Surg 2016;25(9):1517-1522, PMID 27039672; Nimura A et al. JSES Int 2024;8(3):654-660, PMC11064712 | abstract; review open |
| Brachialis >= 4 mm thick at the joint line (lateral, radial nerve) | Omid R et al. Arthroscopy 2012;28(12):1800-1804. PMID 23079289 | abstract |

## How they were planned (Session 2 note)
1. Mark the needed bony landmarks on the BodyParts3D bones: supinator crest apex / tubercle, sublime tubercle,
   capitellar articular margin, radiocapitellar and ulnohumeral joint lines (plus the ones in data/landmarks.json).
2. Place each footprint centre by the published mm distances (mean values), scaled by transepicondylar width
   where the paper gives it; footprint size from the published areas.
3. Build each ligament as a flat band (published width/thickness) from origin footprint to insertion footprint,
   wrapped over the bone so it never passes through it; the artery and aponeurosis as tubes/sheets along the
   described course. Every point gets its source in data/structures.json; where two papers disagree, use the one
   with CT digitisation (Camp) and report the difference.

## Accuracy-check sources (Session 4, used in data/checks.json)
Checked in PubMed on 2026-12-07. The PubMed Central web pages are blocked from the build machine, so only the
Kamineni full text could be read (through the PubMed tool). Hackl and Calfee: full text read from the owner's
PDFs (data/upload/, not committed) on 2026-12-07. Arrigoni and Miller: full text from the owner's PDFs, 2026-12-07
(follow-up 4; Miller is a scan: its OCR numbers were checked against the averages in its text).

| Check | Source | Access | Needed from the full text |
|---|---|---|---|
| 1 PIN on the epicondyle-styloid line | Kamineni S et al. World J Orthop 2017;8(4):310-316. PMID 28473958, PMC5396015, doi 10.5312/wjo.v8.i4.310 | Full text read | elbow flexion used (not stated) |
| 2 PIN vs radial head midline | Arrigoni P et al. J Shoulder Elbow Surg 2019;28(2):365-370. PMID 30392934, doi 10.1016/j.jse.2018.08.019 | Full text read (owner PDF) | done: 90° flexion, forearm hanging, midline fixed in neutral, capsule removed + arthroscopic fluid; PIN-radial head 8.4 / 11.3 / 15.7 mm (pro / neutral / sup, n = 9), all pairs differ |
| 3 Median/radial nerve at the joint | Hackl M et al. Clin Orthop Relat Res 2015;473(11):3627-3634. PMID 26152782, PMC4586229, doi 10.1007/s11999-015-4442-3 | Full text read (owner PDF) | done: axial view through the motion axis (%, M2, R2, widths), sagittal views (M3, R3), Table 1 mean ± SD; rotation has no effect |
| 4 PIN crossing the radius (Thompson) | Calfee RP, Wilson JM, Wong AH. J Bone Joint Surg Am 2011;93(1):81-90. PMID 21209272, PMC3004093, doi 10.2106/JBJS.I.01242 | Full text read (owner PDF) | done: 90° flexion, fixed lateral view, radial length 23.9 cm, supinator exit 5.8 cm and length 3.7 cm, rotation shifts ± SD |
| 5 Cross-sections at 90 deg | Miller CD, Jobe CM, Wright MH. J Shoulder Elbow Surg 1995;4(3):168-174. PMID 7552673, doi 10.1016/s1058-2746(05)80047-3 | Full text read (owner PDF) | done: slices perpendicular to the humerus; Table I (nerve-bone, nerve-capsule) and Table II (narrowest nerve-capsule) per elbow, left elbows = no saline; rotation not varied |

## Fix B sources (flexion corrective shapes; asked from the owner 2026-12-08, all checked in PubMed)
Save each PDF in data/upload/ under the file name given (git-ignored, never committed). Already there:
hackl2015.pdf (median/radial nerve at 90 deg), miller1995.pdf (nerve-capsule at 90 deg), arrigoni2019.pdf, calfee2011.pdf.
| File name | Source | What fix B uses it for | Priority |
|---|---|---|---|
| thoreux2006.pdf | Thoreux P et al. Surg Radiol Anat 2006;28(4):409-415. PMID 16862383, doi 10.1007/s00276-006-0114-z | Anterior capsule insertions; capsule to radial/median nerve and brachial artery at 4 levels; effect of flexion (fresh elbows) | Must |
| unlu2006.pdf | Unlu MC et al. J Shoulder Elbow Surg 2006;15(4):457-462. PMID 16831651, doi 10.1016/j.jse.2005.09.012 | Nerve distances in full flexion, full extension, pronation, supination (only 90 deg data so far) | Must |
| hackl2015injury.pdf | Hackl M et al. Injury 2015;46(4):687-692. PMID 25677826, doi 10.1016/j.injury.2015.01.028 | 3-D course of the PIN round the proximal radius in pronation / neutral / supination (fix B PIN target) | Must |
| murray1995.pdf | Murray WM, Delp SL, Buchanan TS. J Biomech 1995;28(5):513-525. PMID 7775488, doi 10.1016/0021-9290(94)00114-j | Moment arms of biceps, brachialis, brachioradialis, pronator teres, triceps vs flexion and rotation = how far each tendon stays from the axis (no corner cutting, no bowstringing) | Must |
| gelberman1998.pdf | Gelberman RH et al. J Bone Joint Surg Am 1998;80(4):492-501. PMID 9563378, doi 10.2106/00004623-199804000-00005 | Cubital tunnel and ulnar nerve area 0-135 deg (MRI): ulnar nerve shape in deep flexion | Must |
| odriscoll1990.pdf | O'Driscoll SW, Morrey BF, An KN. Arthroscopy 1990;6(2):100-103. PMID 2363775, doi 10.1016/0749-8063(90)90007-z | Capsule capacity 23 ml, least tension at 80 deg: capsule slack / fold vs angle | Helpful |
| diliberti2000.pdf | Diliberti T, Botte MJ, Abrams RA. J Bone Joint Surg Am 2000;82(6):809-813. PMID 10859100, doi 10.2106/00004623-200006000-00007 | PIN crossing 52.0 (pro) vs 33.4 mm (sup) from the capitellum; elbow angle used (full text) | Helpful |
| wright1996.pdf | Wright TW et al. J Bone Joint Surg Am 1996;78(12):1897-1903. PMID 8986667 | Median nerve excursion and strain with elbow motion: limit for nerve stretch in the shapes | Helpful |
| wright2001.pdf | Wright TW et al. J Hand Surg Am 2001;26(4):655-662. PMID 11466640 | Ulnar nerve excursion and strain at the elbow: same limit for the ulnar nerve | Helpful |
Open / abstract is enough (no PDF needed): Cushing T et al. Arthroscopy 2019;35(7):2164-2172, PMID 31272638,
PMC6774249 (review: 90 deg flexion moves all nerves away from the anteromedial portals); Tabor OB et al. J Orthop
Trauma 1995;9(5):427-429, PMID 8537847 (PIN 36.2 / 46.7 / 56.9 mm from the radial head, sup / neutral / pro);
Hohenberger GM et al. Surg Radiol Anat 2018;40(9):1025-1030, PMID 29619502 (PIN exit 60.3 sup / 62.7 mm pro);
Marshall PD et al. J Bone Joint Surg Br 1993;75(1):129-131, PMID 8421009 (pronation moves the PIN away).
Received 2026-12-08 (owner PDFs in data/upload/, never committed; only the numbers used are in data/checks.json
and data/flex.json): unlu2006, hackl2015injury, murray1995, odriscoll1990, wright2001.
- Used to BUILD fix B (tools/build_flex.py): Hackl 2015 CORR 90 deg changes (median-coronoid tip +3.7, radial-anterior
  radial head +3.0 mm) and Unlu 2006 ratios full flexion / 90 deg (median 1.66, radial 0.21) for the 140 deg key;
  O'Driscoll 1990 (capsule least tense at 80 +/- 8 deg = slack in flexion) and Wright 1996 abstract (median nerve
  slack in flexion) for the shape rule: soft tissue in front of the joint moves away from the axis, the capsule stays
  on the bone.
- Used only as CHECK rows (data/checks.json): Unlu portal distances, Hackl Injury PIN A1/A2/D2/B2, Murray moment arms,
  Wright 2001 ulnar nerve strain (+29 +/- 11 % from 10 to 90 deg; the model nerve does not slide, INFO only).
- Not received: thoreux2006, gelberman1998, diliberti2000, wright1996 (abstract only). Still wanted if available.
No paper found with brachialis shape in deep flexion: the muscle shapes will keep volume (modelling rule) and use
Murray 1995 for the tendon line.
