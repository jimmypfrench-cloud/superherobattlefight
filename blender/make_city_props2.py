# Blender: second low-poly props kit (building shapes). Run in Blender; writes window.SBF_PROPS2 to SBF_PROPS2_OUT.
import os, bpy, bmesh, math, random, base64, struct, json
from mathutils import Vector, Matrix
OUT_PATH = os.environ.get('SBF_PROPS2_OUT', '/tmp/city_props2.js')
random.seed(23)
def box(bm, c, s, rz=0.0, taper=None):
    r = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Diagonal((s[0], s[1], s[2], 1)), verts=r['verts'])
    if taper:
        for v in r['verts']:
            if v.co.z > c[2]: v.co.x = c[0] + (v.co.x - c[0])*taper[0]; v.co.y = c[1] + (v.co.y - c[1])*taper[1]
def cyl(bm, c, r, h, seg=8, r2=None, axis='Z'):
    rot = {'Z': Matrix.Identity(4), 'X': Matrix.Rotation(math.pi/2, 4, 'Y'), 'Y': Matrix.Rotation(math.pi/2, 4, 'X')}[axis]
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=(r if r2 is None else r2), depth=h, matrix=Matrix.Translation(c) @ rot)
def lathe(profile, seg=8):
    bm = bmesh.new(); rings = []
    for r, z in profile:
        rings.append([bm.verts.new((0, 0, z))] if r < 1e-6 else [bm.verts.new((r*math.cos(2*math.pi*i/seg), r*math.sin(2*math.pi*i/seg), z)) for i in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i+1) % seg
            if len(a) == 1 and len(b) == 1: continue
            if len(a) == 1: bm.faces.new((a[0], b[j], b[i]))
            elif len(b) == 1: bm.faces.new((a[i], a[j], b[0]))
            else: bm.faces.new((a[i], a[j], b[j], b[i]))
    return bm
def prism(bm, x0, x1, ya, yb, z0, z1, zr):   # gable prism along X: eave at z0..z1 span y ya..yb, ridge at zr
    ym = (ya+yb)/2
    p = [bm.verts.new(v) for v in ((x0, ya, z0), (x0, yb, z0), (x0, ym, zr), (x1, ya, z0), (x1, yb, z0), (x1, ym, zr))]
    for f in ((0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (0, 3, 5, 2), (1, 2, 5, 4)): bm.faces.new([p[i] for i in f])
def fin(bm): bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return bm
def m_crown():
    bm = bmesh.new(); box(bm, (0, 0, -0.40), (1.0, 1.0, 0.2)); box(bm, (0, 0, -0.18), (0.74, 0.74, 0.26)); box(bm, (0, 0, 0.02), (0.5, 0.5, 0.18), taper=(0.8, 0.8))
    box(bm, (0, 0, 0.14), (0.3, 0.3, 0.1)); cyl(bm, (0, 0, 0.34), 0.05, 0.3, 6, r2=0.012); return fin(bm), 20
def m_porch():
    bm = bmesh.new(); box(bm, (0, 0.12, -0.46), (1.0, 0.76, 0.08)); box(bm, (0, -0.32, -0.44), (0.6, 0.2, 0.12)); box(bm, (0, -0.44, -0.48), (0.7, 0.16, 0.04))
    for sx in (-0.44, 0.44): box(bm, (sx, -0.2, -0.04), (0.07, 0.07, 0.8)); box(bm, (sx, 0.45, -0.04), (0.07, 0.07, 0.8))
    box(bm, (0, 0.12, 0.36), (1.0, 0.8, 0.07)); box(bm, (0, -0.25, 0.40), (1.0, 0.08, 0.08)); prism(bm, -0.5, 0.5, -0.32, 0.5, 0.40, 0.4, 0.5)
    return fin(bm), 20
def m_dormer():
    bm = bmesh.new(); box(bm, (0, 0.05, -0.2), (0.8, 0.8, 0.6)); box(bm, (0, -0.36, -0.2), (0.5, 0.06, 0.4)); prism(bm, -0.5, 0.5, -0.5, 0.5, 0.1, 0.1, 0.5); box(bm, (0, -0.4, -0.45), (0.62, 0.1, 0.06)); return fin(bm), 20
def m_chimney():
    bm = bmesh.new(); box(bm, (0, 0, -0.1), (0.7, 0.7, 0.8), taper=(0.92, 0.92)); box(bm, (0, 0, 0.36), (0.9, 0.9, 0.1)); box(bm, (0, 0, 0.44), (0.62, 0.62, 0.08)); cyl(bm, (0, 0, 0.5), 0.14, 0.04, 6); return fin(bm), 20
def m_wtank():
    bm = lathe([(0.0, -0.1), (0.38, -0.1), (0.4, -0.02), (0.4, 0.26), (0.38, 0.28), (0.0, 0.5)][:0] or [(0.0, -0.12), (0.4, -0.12), (0.4, 0.22), (0.0, 0.5)], 10)
    for z in (-0.05, 0.1): cyl(bm, (0, 0, z), 0.43, 0.04, 10)
    for sx in (-0.34, 0.34):
        for sy in (-0.34, 0.34): box(bm, (sx, sy, -0.32), (0.06, 0.06, 0.4))
    box(bm, (0, 0, -0.4), (0.78, 0.04, 0.04)); box(bm, (0, 0, -0.4), (0.04, 0.78, 0.04)); box(bm, (0, 0, -0.5), (0.8, 0.8, 0.02)); return fin(bm), 35
def m_silo():
    bm = lathe([(0.0, -0.5), (0.42, -0.5), (0.42, -0.2), (0.46, -0.18), (0.42, -0.16), (0.42, 0.1), (0.46, 0.12), (0.42, 0.14), (0.42, 0.28), (0.3, 0.4), (0.12, 0.47), (0.0, 0.5)], 10); return fin(bm), 35
def m_bay():
    bm = bmesh.new(); p = [bm.verts.new(v) for v in ((-0.5, 0.5, -0.45), (0.5, 0.5, -0.45), (0.5, 0.0, -0.45), (0.28, -0.5, -0.45), (-0.28, -0.5, -0.45), (-0.5, 0.0, -0.45),
        (-0.5, 0.5, 0.3), (0.5, 0.5, 0.3), (0.5, 0.0, 0.3), (0.28, -0.5, 0.3), (-0.28, -0.5, 0.3), (-0.5, 0.0, 0.3))]
    bm.faces.new([p[i] for i in (0, 5, 4, 3, 2, 1)])
    for i in range(6): bm.faces.new((p[i], p[(i+1) % 6], p[6+(i+1) % 6], p[6+i]))
    top = [bm.verts.new((-0.5, 0.5, 0.3)), bm.verts.new((0.5, 0.5, 0.3)), bm.verts.new((0.5, 0.0, 0.3)), bm.verts.new((0.28, -0.5, 0.3)), bm.verts.new((-0.28, -0.5, 0.3)), bm.verts.new((-0.5, 0.0, 0.3))]
    ap = bm.verts.new((0, 0.0, 0.5))
    for i in range(6): bm.faces.new((top[i], top[(i+1) % 6], ap))
    box(bm, (0, -0.52, -0.45), (0.7, 0.1, 0.05)); return fin(bm), 20
def m_sign():
    bm = bmesh.new(); box(bm, (0, 0, 0.0), (1.0, 0.1, 0.5)); box(bm, (0, -0.07, 0.0), (0.9, 0.06, 0.4)); box(bm, (0, -0.07, 0.3), (1.0, 0.1, 0.06)); box(bm, (0, -0.07, -0.3), (1.0, 0.1, 0.06))
    for sx in (-0.42, 0.42): box(bm, (sx, 0.18, 0.12), (0.05, 0.36, 0.05)); box(bm, (sx, 0.18, -0.12), (0.05, 0.36, 0.05))
    return fin(bm), 20
def m_fence():
    bm = bmesh.new()
    for i in range(7): x = -0.45 + i*0.15; box(bm, (x, 0, -0.08), (0.08, 0.05, 0.8)); box(bm, (x, 0, 0.36), (0.08, 0.05, 0.08), taper=(0.1, 0.5))
    for z in (-0.28, 0.1): box(bm, (0, 0.05, z), (1.0, 0.04, 0.07))
    return fin(bm), 20
def m_stack():
    bm = lathe([(0.0, -0.5), (0.44, -0.5), (0.4, -0.3), (0.34, 0.0), (0.4, 0.0), (0.34, 0.1), (0.28, 0.4), (0.34, 0.44), (0.34, 0.5), (0.0, 0.5)], 10)
    for z in (-0.35, -0.1, 0.2): cyl(bm, (0, 0, z), 0.38 - (z+0.5)*0.12, 0.05, 10)
    return fin(bm), 35
def m_tank():
    bm = lathe([(0.0, -0.5), (0.44, -0.5), (0.44, 0.3), (0.4, 0.34), (0.0, 0.42)], 12)
    for z in (-0.3, -0.05, 0.2): cyl(bm, (0, 0, z), 0.465, 0.05, 12)
    box(bm, (0.0, -0.44, -0.05), (0.08, 0.04, 0.9)); box(bm, (0, 0, 0.36), (0.9, 0.04, 0.03)); box(bm, (0, 0, 0.36), (0.04, 0.9, 0.03))
    return fin(bm), 35
KIT = {'p_crown': m_crown, 'p_porch': m_porch, 'p_dormer': m_dormer, 'p_chimney': m_chimney, 'p_wtank': m_wtank, 'p_silo': m_silo, 'p_bay': m_bay, 'p_sign': m_sign, 'p_fence': m_fence, 'p_stack': m_stack, 'p_tank': m_tank}
def export(bm, smooth_deg):
    bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.normal_update()
    cos_t = math.cos(math.radians(smooth_deg)); index = {}; P = []; N = []; I = []
    for f in bm.faces:
        tri = []
        for l in f.loops:
            v = l.vert; n = Vector((0, 0, 0))
            for g in v.link_faces:
                if f.normal.dot(g.normal) >= cos_t: n += g.normal * g.calc_area()
            if n.length < 1e-9: n = f.normal.copy()
            n.normalize(); gp = (v.co.x, v.co.z, -v.co.y); gn = (n.x, n.z, -n.y)
            key = tuple(round(c, 4) for c in gp) + tuple(round(c, 2) for c in gn)
            if key not in index: index[key] = len(P); P.append(gp); N.append(gn)
            tri.append(index[key])
        I.extend(tri)
    return P, N, I
def b64(fmt, vals): return base64.b64encode(struct.pack('<%d%s' % (len(vals), fmt), *vals)).decode()
def run():
    for o in [o for o in bpy.data.objects if o.name.startswith('PROP2_')]: bpy.data.objects.remove(o, do_unlink=True)
    out = {}; stats = []
    for k, (name, fn) in enumerate(KIT.items()):
        bm, sm = fn()
        me = bpy.data.meshes.new('PROP2_' + name); b2 = bm.copy(); b2.to_mesh(me); b2.free()
        ob = bpy.data.objects.new('PROP2_' + name, me); bpy.context.scene.collection.objects.link(ob); ob.location = ((k % 6)*1.5, 4 + (k//6)*-1.6, 0.5); me.shade_smooth()
        P, N, I = export(bm, sm); bm.free(); mx = max(abs(c) for p in P for c in p)
        out[name] = {'p': b64('h', [round(max(-32767, min(32767, c*32767/0.8))) for p in P for c in p]), 'n': b64('b', [round(c*127) for n in N for c in n]), 'i': b64('H', I)}
        stats.append((name, len(P), len(I)//3, round(mx, 2)))
    open(OUT_PATH, 'w').write('window.SBF_PROPS2 = ' + json.dumps(out, separators=(',', ':')) + ';\n'); return stats
print(run())
