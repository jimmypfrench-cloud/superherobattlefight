# SuperheroBattleFight city props kit. Run inside Blender (Scripting tab, or via Blender MCP).
# Low-poly street furniture, rooftop clutter and building trim. Each mesh fits the unit cube (-0.5..0.5); the game scales it.
# Blender is Z-up, the "front" of a prop faces -Y (game +Z). Export: game = (x, z, -y). Output: SBF_PROPS_OUT (default /tmp/city_props.js)
import bpy, bmesh, math, random, base64, struct, os, json
from mathutils import Vector, Matrix
OUT_PATH = os.environ.get('SBF_PROPS_OUT', '/tmp/city_props.js')
random.seed(11)

def box(bm, c, s, rz=0.0, taper=None):
    r = bmesh.ops.create_cube(bm, size=1.0)
    M = Matrix.Translation(c) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Diagonal((s[0], s[1], s[2], 1))
    bmesh.ops.transform(bm, matrix=M, verts=r['verts'])
    if taper:   # taper = (top_scale_x, top_scale_y): squeeze the top verts
        for v in r['verts']:
            if v.co.z > c[2]: v.co.x = c[0] + (v.co.x - c[0])*taper[0]; v.co.y = c[1] + (v.co.y - c[1])*taper[1]
    return r['verts']

def cyl(bm, c, r, h, seg=8, r2=None, axis='Z'):
    rot = {'Z': Matrix.Identity(4), 'X': Matrix.Rotation(math.pi/2, 4, 'Y'), 'Y': Matrix.Rotation(math.pi/2, 4, 'X')}[axis]
    r_ = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=(r if r2 is None else r2), depth=h, matrix=Matrix.Translation(c) @ rot)
    return r_['verts']

def lathe(profile, seg=8, cz=0.0):
    bm = bmesh.new(); rings = []
    for r, z in profile:
        rings.append([bm.verts.new((0, 0, z + cz))] if r < 1e-6 else [bm.verts.new((r*math.cos(2*math.pi*i/seg), r*math.sin(2*math.pi*i/seg), z + cz)) for i in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i+1) % seg
            if len(a) == 1 and len(b) == 1: continue
            if len(a) == 1: bm.faces.new((a[0], b[j], b[i]))
            elif len(b) == 1: bm.faces.new((a[i], a[j], b[0]))
            else: bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return bm

def fin(bm): bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return bm

def m_hydrant():
    bm = lathe([(0.0, -0.5), (0.30, -0.5), (0.30, -0.42), (0.22, -0.40), (0.20, 0.05), (0.26, 0.10), (0.22, 0.14), (0.16, 0.20), (0.0, 0.36)], 8)
    cyl(bm, (0, 0, 0.12), 0.27, 0.09, 8); cyl(bm, (0, 0, -0.04), 0.1, 0.0, 8)
    for sx in (-1, 1): cyl(bm, (sx*0.30, 0, -0.1), 0.085, 0.16, 6, axis='X')
    cyl(bm, (0, -0.27, -0.1), 0.11, 0.14, 6, axis='Y'); cyl(bm, (0, 0, 0.42), 0.05, 0.12, 6)
    return fin(bm), 35

def m_bench():
    bm = bmesh.new()
    for i, y in enumerate((-0.17, -0.04, 0.09)): box(bm, (0, y, -0.08), (1.0, 0.11, 0.05))
    for i, z in enumerate((0.07, 0.25)): box(bm, (0, 0.22, z), (1.0, 0.05, 0.12))
    for sx in (-0.4, 0.4):
        box(bm, (sx, 0.0, -0.3), (0.06, 0.5, 0.36)); box(bm, (sx, 0.22, 0.05), (0.06, 0.06, 0.6)); box(bm, (sx, -0.04, -0.03), (0.08, 0.5, 0.05))
    return fin(bm), 20

def m_shelter():
    bm = bmesh.new()
    box(bm, (0, 0, 0.45), (1.0, 0.8, 0.07)); box(bm, (0, 0.1, 0.5), (0.9, 0.5, 0.05))
    for sx in (-0.46, 0.46):
        for sy in (-0.34, 0.34): box(bm, (sx, sy, -0.02), (0.06, 0.06, 0.92))
    box(bm, (0, 0.34, 0.0), (0.88, 0.03, 0.75)); box(bm, (-0.46, 0.0, 0.0), (0.03, 0.62, 0.75))
    box(bm, (0, 0.18, -0.32), (0.7, 0.2, 0.05)); box(bm, (0.2, 0.34, 0.1), (0.3, 0.05, 0.4))
    return fin(bm), 20

def _awn(par):
    bm = bmesh.new(); n = 6
    for k in range(n):
        if k % 2 != par: continue
        x0, x1 = -0.5 + k/n, -0.5 + (k+1)/n
        t = [bm.verts.new(p) for p in ((x0, 0.5, 0.40), (x1, 0.5, 0.40), (x1, -0.3, 0.0), (x0, -0.3, 0.0))]; bm.faces.new(t)
        u = [bm.verts.new(p) for p in ((x0, -0.3, 0.0), (x1, -0.3, 0.0), (x1, -0.5, -0.20), (x0, -0.5, -0.20))]; bm.faces.new(u)
        w = [bm.verts.new(p) for p in ((x0, 0.5, 0.36), (x0, -0.3, -0.04), (x1, -0.3, -0.04), (x1, 0.5, 0.36))]; bm.faces.new(w)   # underside
        f = [bm.verts.new(p) for p in ((x0, -0.5, -0.20), (x1, -0.5, -0.20), ((x0+x1)/2, -0.5, -0.5))]; bm.faces.new(f)           # scallop
        f2 = [bm.verts.new(p) for p in ((x0, -0.5, -0.20), ((x0+x1)/2, -0.5, -0.5), (x1, -0.5, -0.20))]; bm.faces.new(f2)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return bm, 30
def m_awning_a(): return _awn(0)
def m_awning_b(): return _awn(1)

def m_balcony():
    bm = bmesh.new(); box(bm, (0, 0, -0.46), (1.0, 1.0, 0.08)); box(bm, (0, -0.47, -0.4), (1.02, 0.06, 0.07))
    for i in range(7): box(bm, (-0.47 + i*0.94/6, -0.47, 0.02), (0.035, 0.035, 0.86))
    for sx in (-0.47, 0.47):
        for k in (1, 2): box(bm, (sx, -0.47 + k*0.31, 0.02), (0.035, 0.035, 0.86))
        box(bm, (sx, 0.0, 0.46), (0.05, 1.0, 0.05))
    box(bm, (0, -0.47, 0.46), (1.0, 0.05, 0.05))
    return fin(bm), 20

def m_ac():
    bm = bmesh.new(); box(bm, (0, 0, -0.1), (1.0, 0.8, 0.7))
    for i in range(5): box(bm, (-0.36 + i*0.18, -0.405, -0.1), (0.07, 0.03, 0.55))
    cyl(bm, (0.0, 0.0, 0.3), 0.36, 0.1, 10); box(bm, (0, 0, 0.37), (0.62, 0.05, 0.03)); box(bm, (0, 0, 0.37), (0.05, 0.62, 0.03))
    box(bm, (0, 0, -0.47), (1.04, 0.84, 0.06)); return fin(bm), 20

def m_antenna():
    bm = bmesh.new(); cyl(bm, (0, 0, 0.0), 0.025, 1.0, 6, r2=0.012)
    for z, w in ((0.30, 0.9), (0.12, 0.7), (-0.06, 0.55), (-0.22, 0.4)): box(bm, (0, 0, z), (w, 0.02, 0.02))
    cyl(bm, (0, 0, -0.47), 0.09, 0.06, 6); return fin(bm), 20

def m_cornice():
    bm = bmesh.new(); box(bm, (0, 0, -0.35), (0.94, 0.94, 0.3)); box(bm, (0, 0, -0.1), (0.98, 0.98, 0.2), taper=(1.0, 1.0)); box(bm, (0, 0, 0.12), (1.0, 1.0, 0.24)); box(bm, (0, 0, 0.38), (1.0, 1.0, 0.24), taper=(0.9, 0.9))
    return fin(bm), 25

def m_planter():
    bm = bmesh.new(); box(bm, (0, 0, -0.05), (1.0, 1.0, 0.9), taper=(1.0, 1.0)); box(bm, (0, 0, 0.44), (1.08, 1.08, 0.12)); return fin(bm), 20

def m_bush():
    bm = bmesh.new(); r = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.5)
    for v in r['verts']: v.co = v.co*Vector((1.0, 1.0, 0.85)) * (0.88 + 0.24*random.random())
    for v in bm.verts: v.co.z -= 0.06
    return fin(bm), 5

def m_bin():
    bm = lathe([(0.0, -0.5), (0.34, -0.5), (0.40, 0.30), (0.43, 0.34), (0.43, 0.42), (0.30, 0.46), (0.12, 0.5), (0.0, 0.5)], 8)
    cyl(bm, (0, 0, 0.0), 0.44, 0.07, 8); return fin(bm), 35

def m_mailbox():
    bm = bmesh.new(); box(bm, (0, 0, -0.3), (0.6, 0.55, 0.4)); box(bm, (0, 0, 0.02), (0.64, 0.58, 0.28), taper=(1.0, 1.0)); box(bm, (0, 0, 0.3), (0.66, 0.6, 0.18), taper=(0.7, 0.8))
    cyl(bm, (0, 0, -0.46), 0.3, 0.08, 8); return fin(bm), 25

def m_tl_pole():   # traffic light: pole, arm and signal head (front = -Y)
    bm = bmesh.new(); cyl(bm, (-0.38, 0, -0.04), 0.035, 0.92, 6, r2=0.028); cyl(bm, (-0.38, 0, -0.49), 0.07, 0.04, 6)
    box(bm, (-0.1, 0, 0.40), (0.56, 0.035, 0.035)); box(bm, (0.12, -0.02, 0.28), (0.15, 0.13, 0.4))
    for dz in (0.36, 0.28, 0.20): cyl(bm, (0.12, -0.095, dz), 0.04, 0.035, 6, axis='Y')
    box(bm, (0.12, -0.02, 0.485), (0.19, 0.17, 0.02)); return fin(bm), 25

def m_bollard():
    bm = lathe([(0.0, -0.5), (0.34, -0.5), (0.3, -0.4), (0.26, 0.2), (0.3, 0.32), (0.22, 0.46), (0.0, 0.5)], 7); return fin(bm), 35

def m_pine():
    bm = bmesh.new()
    for z, r, h in ((-0.30, 0.50, 0.46), (-0.02, 0.40, 0.42), (0.24, 0.29, 0.38)):
        cyl(bm, (0, 0, z), r, h, 7, r2=0.0)
    return fin(bm), 20

def m_vent():
    bm = lathe([(0.0, -0.5), (0.18, -0.5), (0.18, -0.1), (0.1, -0.05), (0.1, 0.12), (0.42, 0.18), (0.45, 0.34), (0.0, 0.5)], 8); return fin(bm), 35

def m_dish():
    bm = lathe([(0.0, -0.08), (0.16, -0.05), (0.32, 0.02), (0.46, 0.14), (0.44, 0.16), (0.30, 0.06), (0.14, 0.0), (0.0, -0.02)], 10)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(-0.6, 3, 'X'), verts=bm.verts[:])
    cyl(bm, (0, 0.0, -0.3), 0.03, 0.4, 5); box(bm, (0, 0.0, -0.49), (0.3, 0.3, 0.04)); box(bm, (0, -0.19, 0.12), (0.03, 0.03, 0.24)); return fin(bm), 25

def m_barrel():
    bm = lathe([(0.0, -0.5), (0.36, -0.5), (0.40, -0.35), (0.38, -0.32), (0.43, 0.0), (0.38, 0.32), (0.40, 0.35), (0.40, 0.5), (0.0, 0.5)], 9)
    for z in (-0.18, 0.18): cyl(bm, (0, 0, z), 0.44, 0.05, 9)
    return fin(bm), 40

def m_fountain():
    bm = lathe([(0.0, -0.5), (0.5, -0.5), (0.5, -0.28), (0.44, -0.26), (0.44, -0.34), (0.0, -0.34)], 12)
    bm2 = lathe([(0.0, -0.34), (0.12, -0.34), (0.1, -0.05), (0.3, -0.05), (0.32, 0.0), (0.0, -0.02)], 10)
    bm2.verts.ensure_lookup_table(); mesh = bpy.data.meshes.new('t'); bm2.to_mesh(mesh); bm.from_mesh(mesh); bpy.data.meshes.remove(mesh)
    cyl(bm, (0, 0, 0.18), 0.05, 0.4, 6); cyl(bm, (0, 0, 0.44), 0.16, 0.08, 8, r2=0.02); return fin(bm), 35

def m_awnpost():  # lamp post with a curved arm and housing (a prettier street lamp)
    bm = bmesh.new(); cyl(bm, (0, 0, 0.0), 0.03, 1.0, 6, r2=0.02); cyl(bm, (0, 0, -0.47), 0.06, 0.06, 6)
    box(bm, (0.0, -0.1, 0.46), (0.045, 0.28, 0.045)); box(bm, (0.0, -0.26, 0.47), (0.12, 0.24, 0.05), taper=(0.9, 0.9)); return fin(bm), 25

def m_pilaster():
    bm = bmesh.new(); box(bm, (0, 0, -0.46), (1.0, 1.0, 0.08)); box(bm, (0, 0, -0.38), (0.84, 0.84, 0.08)); cyl(bm, (0, 0, 0.0), 0.34, 0.72, 8)
    box(bm, (0, 0, 0.39), (0.86, 0.86, 0.08)); box(bm, (0, 0, 0.46), (1.0, 1.0, 0.08)); return fin(bm), 30

KIT = {'p_hydrant': m_hydrant, 'p_bench': m_bench, 'p_shelter': m_shelter, 'p_awn_a': m_awning_a, 'p_awn_b': m_awning_b, 'p_balcony': m_balcony,
       'p_ac': m_ac, 'p_antenna': m_antenna, 'p_cornice': m_cornice, 'p_planter': m_planter, 'p_bush': m_bush, 'p_bin': m_bin, 'p_mailbox': m_mailbox,
       'p_tlight': m_tl_pole, 'p_bollard': m_bollard, 'p_pine': m_pine, 'p_vent': m_vent, 'p_dish': m_dish, 'p_barrel': m_barrel, 'p_fountain': m_fountain,
       'p_lamp2': m_awnpost, 'p_pilaster': m_pilaster}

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
    for o in [o for o in bpy.data.objects if o.name.startswith('PROP_')]: bpy.data.objects.remove(o, do_unlink=True)
    out = {}; stats = []
    for k, (name, fn) in enumerate(KIT.items()):
        bm, sm = fn()
        me = bpy.data.meshes.new('PROP_' + name); b2 = bm.copy(); b2.to_mesh(me); b2.free()
        ob = bpy.data.objects.new('PROP_' + name, me); bpy.context.scene.collection.objects.link(ob); ob.location = ((k % 8)*1.4, (k//8)*-1.6, 0.5); me.shade_smooth()
        P, N, I = export(bm, sm); bm.free(); mx = max(abs(c) for p in P for c in p)
        flat_p = [round(max(-32767, min(32767, c*32767/0.8))) for p in P for c in p]; flat_n = [round(c*127) for n in N for c in n]
        out[name] = {'p': b64('h', flat_p), 'n': b64('b', flat_n), 'i': b64('H', I)}; stats.append((name, len(P), len(I)//3, round(mx, 2)))
    js = '// Generated by blender/make_city_props.py\nwindow.SBF_PROPS = ' + json.dumps(out, separators=(',', ':')) + ';\n'
    open(OUT_PATH, 'w').write(js); return stats, len(js)

print(run())
