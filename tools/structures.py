"""Write data/structures.json: one entry per exported structure + the SPEC items still missing.
Called by tools/build_models.py (Session 2). Later sessions add fields (moves_with, injuries, approaches)."""
import os, json, collections
import ecfg

MISSING = {   # SPEC items with no atlas object (INVENTORY.md); built later from published attachment points
    'Lateral ulnar collateral ligament (LUCL)': 'ligaments',
    'Accessory lateral collateral ligament': 'ligaments',
    'Bicipital aponeurosis': 'muscles',
    'Radial recurrent artery (leash of Henry)': 'vessels',
}
PARTIAL = {'Ulnar collateral ligament.r': 'one atlas object for the whole MCL; anterior, posterior and '
                                          'transverse bundles not separated'}


def status(it):
    if it['src'] in PARTIAL:
        return 'partial'
    if it['group'] == 'bones':
        return 'replaced' if it['source'].startswith('BodyParts3D') else 'ok'
    return 'smoothed' if 'smoothed' in it else 'ok'


def write(items, band, sizes, log):
    root = ecfg.ROOT
    out, tri = [], collections.Counter()
    ids = set()
    for it in items:
        sid = ecfg.slug(it['name'])
        assert sid not in ids, sid
        ids.add(sid)
        e = dict(id=sid, name=it['name'], group=it['group'], file='models/%s.glb' % it['group'],
                 node=it['name'], atlas=it['src'], kind=it['kind'], spec=it['spec'], extra=not it['spec'],
                 status=status(it), source=it['source'], materials=it['materials'], triangles=it['tris'],
                 visible=it['group'] != 'attachments' and not ecfg.HIDDEN.search(it['src']), moves_with=None)
        if it['src'] in PARTIAL:
            e['note'] = PARTIAL[it['src']]
        if 'smoothed' in it:
            e['smoothed_max_mm'] = it['smoothed']
        if 'fit' in it:
            e['fit'] = it['fit']
        if it.get('caps'):
            e['cut_caps'] = it['caps']
        out.append(e)
        tri[it['group']] += it['tris']
    for name, g in MISSING.items():
        out.append(dict(id=ecfg.slug(name), name=name, group=g, file=None, node=None, atlas=None,
                        spec=[name], extra=False, status='missing',
                        todo='build as a band/tube between published attachment points (sources: owner, '
                             'Session 2 question 3)'))
    doc = dict(
        _about='Structures of the right elbow model (Session 2, tools/build_models.py). status: ok | '
               'smoothed (coarse atlas mesh, one Loop subdivision, shape change <= 0.3 mm) | replaced '
               '(BodyParts3D bone) | partial | missing. visible = default in the viewer. extra = atlas '
               'structure not on the SPEC list. moves_with: filled in Session 3 (rig).',
        frame='model frame: metres, +x patient left, +y up, +z anterior (Z-Anatomy x, z, -y)',
        crop_band_model_y=[round(band[0], 4), round(band[1], 4)],
        files={g: dict(path='models/%s.glb' % g, triangles=tri[g], mb=round(sizes[g][1], 2))
               for g in ecfg.GROUPS},
        colours=ecfg.COLOURS,
        total_triangles=sum(tri.values()),
        structures=out)
    json.dump(doc, open(os.path.join(root, 'data/structures.json'), 'w'), indent=1)
    log('per group (objects, triangles, MB raw -> meshopt):')
    for g in ecfg.GROUPS:
        log('  %-12s %3d %7d  %.2f -> %.2f' % (g, sum(e['group'] == g for e in out if e['file']), tri[g],
                                             *sizes[g]))
    log('total triangles %d; missing %d' % (sum(tri.values()), len(MISSING)))
