"""Session 2 settings: which Z-Anatomy objects go into models/, their group, material and colour.
Atlas frame: metres, +z up, +y posterior, right side x < 0 (for the right arm, lateral = -x).
Model frame (glTF / three.js, used in models/ and data/*.json): x = atlas x, y = atlas z, z = -atlas y
(so +y up, +z anterior, +x towards the patient's left)."""
import os, re, json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDED = json.load(open(os.path.join(ROOT, 'data/needed.json')))
GROUPS = ['bones', 'ligaments', 'muscles', 'nerves', 'vessels', 'attachments']
LIMB_X = -0.17          # attachment footprints: box centre must be lateral to this (excludes trunk)
# Extra atlas structures in the crop band that are not on the SPEC list (Session 1 INVENTORY.md)
EXTRAS = {
    'ligaments': r'^(Interosseous membrane of forearm|Oblique cord|Quadrate ligament)\.r$',
    'muscles': r'^(Abductor pollicis longus|Extensor digiti minimi|Extensor pollicis longus|'
               r'Flexor pollicis longus|Bicipitoradial bursa|Subtendinous bursa of triceps brachii muscle|'
               r'Antebrachial fascia|Brachial fascia|(Lateral|Medial) intermuscular septum of arm)\.r$',
    'vessels': r'^(\(Ulnar recurrent artery\)|Brachial veins|Common interosseous artery|Deep brachial artery|'
               r'Inferior ulnar collateral artery|Median antebrachial vein|Middle collateral artery|'
               r'Posterior interosseous artery|Radial collateral artery|Radial veins|'
               r'Recurrent interosseous artery|Superior ulnar collateral artery|Ulnar veins)\.r$',
    'nerves': r'^(Inferior lateral brachial cutaneous nerve|Medial brachial cutaneous nerve|'
              r'Muscular branches of (median|radial|ulnar) nerve|Musculocutaneous nerve)\.r$',
}
ATTACH = re.compile(r'\.[oe]\d*r$')          # footprint suffixes .or .er .o1r ...
# Ligament session: replaced by bands between published footprints (tools/build_ligaments.py)
REPLACED = re.compile(r'^(Ulnar collateral ligament|Radial collateral ligament)\.r$')
# Coarse in the atlas (INVENTORY.md): one Loop subdivision, shape change <= 0.3 mm (owner: yes, Session 2)
SMOOTH = re.compile(r'^((Long|Short) head of biceps brachii|Brachialis muscle|(Long|Lateral|Medial) head of '
                    r'triceps brachii|(Humeral|Ulnar) head of extensor carpi ulnaris|Flexor carpi radialis|'
                    r'(Humero-ulnar|Radial) head of flexor digitorum superficialis|(Humeral|Ulnar) head of flexor '
                    r'carpi ulnaris|Articular capsule of elbow joint|Radial collateral ligament|'
                    r'Ulnar collateral ligament)\.r$')
# Sheets: cut, but the cut is not closed with a cap. Hidden by default in the viewer: fascia.
NOCAP = re.compile(r'fascia|septum|membrane', re.I)
HIDDEN = re.compile(r'fascia', re.I)
COLOURS = {   # SPEC: bone ivory, muscle red, tendon white, nerve yellow, artery red, vein blue
    'bone': '#e9e1c9', 'cartilage': '#cfe0e6', 'ligament': '#e4ddc8', 'capsule': '#d8cbb4',
    'muscle': '#a8352b', 'tendon': '#f1efe6', 'fascia': '#e6d6cc', 'bursa': '#bcd3ec',
    'nerve': '#f0cf2e', 'artery': '#cc2222', 'vein': '#2c58b5', 'origin': '#e08a2c', 'insertion': '#3c64c8'}


def spec_items():
    """(group, item) for every SPEC item with its regex."""
    for g in ('bones', 'ligaments', 'muscles', 'nerves', 'vessels'):
        for it in NEEDED[g]:
            yield g, it


def classify(name, system):
    """-> (group, [SPEC names]) or None. name = atlas object name."""
    if not name.endswith('r') or REPLACED.search(name):
        return None
    hits = [(g, it['name']) for g, it in spec_items() if re.search(it['match'], name, re.I)
            and name.endswith('.r')]
    if hits:
        return hits[0][0], [h[1] for h in hits]
    for g, rx in EXTRAS.items():
        if re.search(rx, name):
            return g, []
    if system == 2 and ATTACH.search(name):
        return 'attachments', []
    return None


def material(group, atlas_mat, obj_name):
    m = (atlas_mat or '').lower()
    if group == 'attachments':
        return 'origin' if re.search(r'\.o\d*r$', obj_name) else 'insertion'
    if group == 'bones':
        return 'cartilage' if 'cartilage' in m else 'bone'
    if group == 'nerves':
        return 'nerve'
    if group == 'vessels':
        return 'vein' if 'vein' in m or re.search(r'vein', obj_name, re.I) else 'artery'
    if group == 'ligaments':
        return 'capsule' if 'capsule' in m else 'ligament'
    for k in ('tendon', 'fascia', 'bursa'):
        if k in m:
            return k
    return 'muscle'


def clean_name(n):
    """'Median nerve.r' -> 'Median nerve'; 'Supinator.er' -> 'Supinator (insertion)'."""
    base, suf = n.rsplit('.', 1) if '.' in n else (n, '')
    base = base.strip()
    if base.startswith('(') and base.endswith(')'):
        base = base[1:-1]
    m = re.match(r'^([oe])(\d*)r$', suf)
    if m:
        base = '%s (%s%s)' % (base, 'origin' if m.group(1) == 'o' else 'insertion',
                              ' ' + m.group(2) if m.group(2) else '')
    return base.replace(':', '-')


def slug(n):
    return re.sub(r'[^a-z0-9]+', '_', n.lower()).strip('_')
