# SuperheroBattleFight mesh kit. Run inside Blender (Scripting tab, or via Blender MCP).
# Builds the low-poly meshes the game uses and writes them to OUT_PATH as a JS file
# (public/meshes.js). Blender is Z-up; the game is Y-up with the hero facing +Z, so on export
# game = (x, z, -y).
#
# Every mesh fits the unit cube (-0.5..0.5) like the game's built-in box, so the game scales it
# with the same matrices. Normals are area-weighted "smooth by angle", so big flat faces stay
# flat and bevels/curves shade smoothly.
import bpy, bmesh, math, random, base64, struct, os, json
from mathutils import Vector

OUT_PATH = os.environ.get('SBF_OUT', '/tmp/sbf_meshes.js')
random.seed(7)

def lathe(profile, seg=14):
    """profile: list of (radius, z) from bottom to top; radius 0 makes a pole."""
    bm = bmesh.new(); rings = []
    for r, z in profile:
        if r < 1e-6: rings.append([bm.verts.new((0, 0, z))]); continue
        rings.append([bm.verts.new((r*math.cos(2*math.pi*i/seg), r*math.sin(2*math.pi*i/seg), z)) for i in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i+1) % seg
            if len(a) == 1: bm.faces.new((a[0], b[j], b[i]))
            elif len(b) == 1: bm.faces.new((a[i], a[j], b[0]))
            else: bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm

def bevel_all(bm, offset, segs):
    bmesh.ops.bevel(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], offset=offset, segments=segs, profile=0.5, affect='EDGES')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

def m_bbox():       # armor plate / block with softened edges
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bevel_all(bm, 0.075, 3); return bm, 50

def m_limb():       # tapered capsule: arms, legs, boots
    cap, rb, rt, prof = 0.22, 0.43, 0.5, []
    for j in range(7):
        th = math.pi/2*j/6; prof.append((rb*math.sin(th), -0.5 + cap*(1-math.cos(th))))
    prof.append((rt*0.97, 0.0))
    for j in range(1, 7):
        th = math.pi/2*(1 - j/6); prof.append((rt*math.sin(th), 0.5 - cap*(1-math.cos(th))))
    return lathe(prof, 14), 70

def m_head():       # egg with a narrower jaw
    prof = []
    for k in range(0, 17):
        t = k/16; r = 0.5*(math.sin(math.pi*t) ** 0.62)*(0.78 + 0.22*t)
        prof.append((r if 0 < k < 16 else 0, t-0.5))
    bm = lathe(prof, 16)
    for v in bm.verts: v.co.y *= 1.0 if v.co.y < 0 else 1.0
    return bm, 70

def m_chest():      # V-taper torso: wide shoulders, narrow waist
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        if v.co.z < 0: v.co.x *= 0.64; v.co.y *= 0.78
    bevel_all(bm, 0.09, 3); return bm, 50

def m_shard():      # chunky debris
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.5)
    for v in bm.verts:
        v.co *= random.uniform(0.62, 1.12); v.co.z *= 0.6; v.co.x *= 1.08
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return bm, 2

def m_ring():       # thin torus in the ground plane (shockwaves)
    bm = bmesh.new(); R, r, N, n = 0.5, 0.03, 40, 8; grid = []
    for i in range(N):
        a = 2*math.pi*i/N; row = []
        for j in range(n):
            b = 2*math.pi*j/n; rr = R + r*math.cos(b)
            row.append(bm.verts.new((rr*math.cos(a), rr*math.sin(a), r*math.sin(b))))
        grid.append(row)
    for i in range(N):
        for j in range(n): bm.faces.new((grid[i][j], grid[(i+1) % N][j], grid[(i+1) % N][(j+1) % n], grid[i][(j+1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return bm, 80

def m_dome():       # half sphere on a flat base: shoulder pads, knee caps
    prof = [(0, 0), (0.5, 0)] + [(0.5*math.cos(math.pi/2*k/6), 0.5*math.sin(math.pi/2*k/6)) for k in range(1, 7)]
    prof[-1] = (0, 0.5)
    return lathe(prof, 16), 50

def m_cape():       # two-sided cloth with folds, a widening hem and a ragged edge
    bm = bmesh.new(); nx, ny = 8, 13; layers = []
    for off, want in ((0.0, -1), (0.03, 1)):
        g = []
        for j in range(ny):
            zb = 0.5 - j/(ny-1); d = 0.5 - zb; row = []
            for i in range(nx):
                u = i/(nx-1) - 0.5; x = u*(1 + 0.22*d)
                y = 0.22*d**1.4 + 0.035*math.sin(u*12 + d*2)*d + off
                z = zb - (0.035*(i % 2) if j == ny-1 else 0)
                row.append(bm.verts.new((x, y, z)))
            g.append(row)
        fs = [bm.faces.new((g[j][i], g[j][i+1], g[j+1][i+1], g[j+1][i])) for j in range(ny-1) for i in range(nx-1)]
        bm.normal_update()
        for f in fs:
            if (f.normal.y*want) < 0: f.normal_flip()
        layers.append(g)
    return bm, 85

def m_spindle():    # blunt head, sharp tail along +Z: sparks, missiles, bolts
    prof = [(0, -0.5), (0.1, -0.3), (0.23, -0.05), (0.25, 0.18), (0.17, 0.4), (0, 0.5)]
    return lathe(prof, 8), 60

# ---- customization gear meshes (hair, horns, ears, wings, armor, helmet, emblems, capes, weapon blades) -------------------------
# Blender is Z-up and the hero faces -Y here (game +Z), so "forward" in this file is -Y and "back" is +Y.

def _link(bm, rings, seg):
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i+1) % seg
            if len(a) == 1 and len(b) == 1: continue
            if len(a) == 1: bm.faces.new((a[0], b[j], b[i]))
            elif len(b) == 1: bm.faces.new((a[i], a[j], b[0]))
            else: bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

def _tube(sections, seg=8, caps=(True, True)):
    """sections: list of (cx, cy, cz, rx, ry). A radius of 0 at either end makes a pole."""
    bm = bmesh.new(); rings = []
    for (cx, cy, cz, rx, ry) in sections:
        if rx < 1e-5 and ry < 1e-5: rings.append([bm.verts.new((cx, cy, cz))]); continue
        rings.append([bm.verts.new((cx + rx*math.cos(2*math.pi*i/seg), cy + ry*math.sin(2*math.pi*i/seg), cz)) for i in range(seg)])
    if caps[0] and len(rings[0]) > 1: rings.insert(0, [bm.verts.new((sections[0][0], sections[0][1], sections[0][2]))])
    if caps[1] and len(rings[-1]) > 1: rings.append([bm.verts.new((sections[-1][0], sections[-1][1], sections[-1][2]))])
    _link(bm, rings, seg); return bm

def _bar(bm, a, b, w, h, up=(0, 0, 1)):
    a, b = Vector(a), Vector(b); d = (b - a).normalized(); u = Vector(up)
    s = d.cross(u)
    if s.length < 1e-6: s = d.cross(Vector((0, 1, 0)))
    s.normalize(); u2 = s.cross(d).normalized()
    vs = [bm.verts.new(p + s*sx*w/2 + u2*sy*h/2) for p in (a, b) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    fs = [bm.faces.new((vs[0], vs[1], vs[2], vs[3])), bm.faces.new((vs[7], vs[6], vs[5], vs[4]))]
    for i in range(4):
        j = (i+1) % 4; fs.append(bm.faces.new((vs[i], vs[4+i], vs[4+j], vs[j])))
    bmesh.ops.recalc_face_normals(bm, faces=fs)

def _panel(bm, pts, th=0.005):
    area = sum(pts[i][0]*pts[(i+1) % len(pts)][1] - pts[(i+1) % len(pts)][0]*pts[i][1] for i in range(len(pts)))
    if area < 0: pts = pts[::-1]
    top = [bm.verts.new((x, y, z + th)) for x, y, z in pts]; bot = [bm.verts.new((x, y, z - th)) for x, y, z in pts]
    bm.faces.new(top); bm.faces.new(bot[::-1])

def _extrude_poly(pts, thick_fn, plane='xz'):
    """pts are 2D outline points; thick_fn(pt) gives the half thickness at each outline point. plane xz: faces -Y."""
    bm = bmesh.new(); fr = []; bk = []
    for p in pts:
        t = thick_fn(p)
        if plane == 'xz': fr.append(bm.verts.new((p[0], -t, p[1]))); bk.append(bm.verts.new((p[0], t, p[1])))
        else: fr.append(bm.verts.new((t, -p[1], p[0]))); bk.append(bm.verts.new((-t, -p[1], p[0])))   # plane 'yz': p = (game y, game z); thickness along x
    n = len(pts); f1 = bm.faces.new(fr); f2 = bm.faces.new(bk[::-1]); sides = []
    for i in range(n):
        j = (i+1) % n; sides.append(bm.faces.new((fr[i], fr[j], bk[j], bk[i])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], quad_method='BEAUTY', ngon_method='EAR_CLIP')
    return bm

def m_horn():       # curved, ridged horn along +Z, curving forward
    N = 12; sec = []
    for k in range(N+1):
        t = k/N; r = 0.2*(1-t)**0.85*(1 + 0.10*math.sin(t*24)) + (0.0 if k == N else 0.006)
        sec.append((0, -0.34*t*t, -0.5 + t, r if k < N else 0, r*0.92 if k < N else 0))
    return _tube(sec, 9), 50

def m_ear():        # pointed ear, slightly cupped
    sec = []
    for k in range(9):
        t = k/8; sec.append((0, 0.06*t, -0.5 + t, 0.46*(1-t)**0.72 if k < 8 else 0, 0.12*(1-t)**0.55 if k < 8 else 0))
    return _tube(sec, 10), 55

def m_feather():    # flat leaf vane with a raised quill, length along Z
    bm = bmesh.new(); rings = []
    for k in range(12):
        t = k/11; z = -0.5 + t
        if k == 0 or k == 11: rings.append([bm.verts.new((0, 0.03*math.sin(math.pi*t), z))]); continue
        w = 0.44*math.sin(math.pi*t**0.72)**0.85; cy = 0.05*math.sin(math.pi*t)
        rings.append([bm.verts.new((w, cy, z)), bm.verts.new((0, cy + 0.045, z)), bm.verts.new((-w, cy, z)), bm.verts.new((0, cy - 0.035, z))])
    _link(bm, rings, 4); return bm, 40

def m_wing():       # bat / dragon wing: arm and finger bones with a scalloped membrane, flat in the XY plane, span along +X
    bm = bmesh.new()
    S = (-0.5, 0.02, 0); W = (-0.12, -0.22, 0.02); R = (-0.5, 0.2, 0)
    tips = [(0.5, -0.1, 0), (0.4, 0.12, 0), (0.17, 0.3, 0), (-0.14, 0.34, 0)]
    prev = tips[0]; panels = []
    def sc(a, b, pull=0.2): m = ((a[0]+b[0])/2, (a[1]+b[1])/2, 0); return (m[0] + (W[0]-m[0])*pull, m[1] + (W[1]-m[1])*pull, 0)
    for a, b in zip(tips, tips[1:]): panels.append([W, a, sc(a, b), b])
    panels.append([W, tips[-1], (R[0]+0.18, R[1]-0.02, 0), R]); panels.append([S, W, R])
    for p in panels: _panel(bm, p, 0.004)
    for a, b, w in [(S, W, 0.07)] + [(W, t, 0.045) for t in tips]: _bar(bm, (a[0], a[1], a[2]+0.012), (b[0], b[1], b[2]+0.012), w, 0.04)
    for v in bm.verts: x, y, z = v.co; v.co = Vector((x, z, -y))   # stand the wing up: span along x, arm on top, fingers fanning downward (game XY plane)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm, 40

def m_pauldron():   # stepped, layered shoulder armor
    prof = [(0, -0.5), (0.5, -0.5), (0.5, -0.38), (0.46, -0.33), (0.47, -0.12), (0.4, -0.07), (0.41, 0.12), (0.32, 0.18), (0.32, 0.32), (0.18, 0.42), (0.0, 0.5)]
    return lathe(prof, 16), 38

def m_helm():       # knight helmet shell: dome, brow ridge and neck guard
    prof = [(0, -0.5), (0.36, -0.5), (0.44, -0.4), (0.47, -0.2), (0.5, 0.0), (0.5, 0.1), (0.47, 0.12), (0.5, 0.2), (0.44, 0.34), (0.3, 0.46), (0, 0.5)]
    bm = lathe(prof, 16)
    for v in bm.verts: v.co.x *= 0.94; v.co.y *= 1.0
    return bm, 40

def m_tuft():       # tapered, curved hair strand or crest spike, along +Z, sweeping back
    sec = []
    for k in range(8):
        t = k/7; r = (1-t)**0.8
        sec.append((0, 0.22*t*t, -0.5 + t, 0.24*r if k < 7 else 0, 0.13*r if k < 7 else 0))
    return _tube(sec, 7), 50

def m_tail():       # slim S-curved tail, along +Z
    sec = []
    for k in range(13):
        t = k/12; r = 0.15*(1 - 0.72*t) + (0.03 if k < 12 else 0)
        sec.append((0, 0.26*math.sin(t*math.pi*1.15), -0.5 + t, r if k < 12 else 0, r if k < 12 else 0))
    return _tube(sec, 8), 50

def m_tailfox():    # bushy tail
    sec = []
    for k in range(11):
        t = k/10; r = 0.08 + 0.26*math.sin(math.pi*min(1, t**0.8))*(1-0.25*t)
        sec.append((0, 0.2*t*t, -0.5 + t, r if k < 10 else 0, r if k < 10 else 0))
    return _tube(sec, 10), 55

def _flat(pts):
    return _extrude_poly(pts, lambda p: 0.1)

def m_emb_star():
    pts = [(math.sin(a)*(0.5 if i % 2 == 0 else 0.21), math.cos(a)*(0.5 if i % 2 == 0 else 0.21)) for i in range(10) for a in [i*math.pi/5]]
    return _flat(pts[::-1]), 10

def m_emb_shield():
    return _flat([(-0.46, 0.48), (0.46, 0.48), (0.46, 0.04), (0.32, -0.26), (0, -0.5), (-0.32, -0.26), (-0.46, 0.04)][::-1]), 10

def m_emb_bolt():
    return _flat([(0.05, 0.5), (-0.3, -0.04), (-0.04, -0.04), (-0.14, -0.5), (0.3, 0.08), (0.04, 0.08), (0.24, 0.5)][::-1]), 10

def m_emb_chev():
    return _flat([(-0.5, 0.5), (-0.2, 0.5), (0, 0.12), (0.2, 0.5), (0.5, 0.5), (0.5, 0.2), (0, -0.5), (-0.5, 0.2)][::-1]), 10

def m_collar():     # standing cape collar, flares at the top
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        if v.co.z > 0: v.co.x *= 1.35; v.co.y += 0.18
    bevel_all(bm, 0.05, 2); return bm, 45

def m_cape_tatter():  # ragged, torn-hem cape
    bm = bmesh.new(); nx, ny = 11, 13; random.seed(11)
    for off, want in ((0.0, -1), (0.03, 1)):
        g = []
        for j in range(ny):
            zb = 0.5 - j/(ny-1); d = 0.5 - zb; row = []
            for i in range(nx):
                u = i/(nx-1) - 0.5; x = u*(1 + 0.3*d)
                y = 0.22*d**1.4 + 0.04*math.sin(u*13 + d*2)*d + off
                z = zb
                if j == ny-1: z -= 0.14*((i*7) % 3)/2 + 0.04
                elif j == ny-2: z -= 0.05*((i*5) % 4)/3
                row.append(bm.verts.new((x, y, z)))
            g.append(row)
        fs = [bm.faces.new((g[j][i], g[j][i+1], g[j+1][i+1], g[j+1][i])) for j in range(ny-1) for i in range(nx-1)]
        bm.normal_update()
        for f in fs:
            if (f.normal.y*want) < 0: f.normal_flip()
    return bm, 85

def _blade(wfn, thick=0.5, curve=0.0, N=14, single_edge=False):
    """Blade along Z: tip at z=-0.5, base at +0.5. Width along X (full -0.5..0.5), thickness along Y."""
    bm = bmesh.new(); rings = []
    for k in range(N+1):
        t = k/N; z = -0.5 + t; w = wfn(t); cy = -curve*(1-t)**2
        if k == 0: rings.append([bm.verts.new((0.0 if not single_edge else -0.0, cy, z))]); continue
        th = thick*min(1.0, t*5)
        if single_edge: ring = [bm.verts.new((w, cy + th, z)), bm.verts.new((-0.1*w, cy + th*0.7, z)), bm.verts.new((-w, cy, z)), bm.verts.new((-0.1*w, cy - th*0.7, z)), bm.verts.new((w, cy - th, z))]
        else: ring = [bm.verts.new((-w, cy, z)), bm.verts.new((-w*0.55, cy + th, z)), bm.verts.new((w*0.55, cy + th, z)), bm.verts.new((w, cy, z)), bm.verts.new((w*0.55, cy - th, z)), bm.verts.new((-w*0.55, cy - th, z))]
        rings.append(ring)
    n = len(rings[-1]); _link(bm, rings, n)
    cap = bm.faces.new(rings[-1][::-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return bm

def m_blade():      # straight double-edged blade with a pointed tip
    return _blade(lambda t: 0.5 if t > 0.22 else 0.5*math.sqrt(max(t, 0)/0.22)), 20

def m_kblade():     # curved single-edge blade
    return _blade(lambda t: 0.5 if t > 0.16 else 0.5*math.sqrt(max(t, 0)/0.16), 0.5, 0.1, 16, True), 20

def m_leaf():       # spear head
    return _blade(lambda t: max(0.12, 0.5*math.sin(math.pi*(t**0.8))**0.7), 0.5), 30

def m_axehead():    # bearded axe blade, thickness along X, edge facing +Z
    pts = [(-0.12, -0.5), (0.12, -0.5), (0.2, -0.22), (0.5, 0.0), (0.44, 0.22), (0.22, 0.4), (0.0, 0.5), (-0.22, 0.4), (-0.44, 0.22), (-0.5, 0.0), (-0.2, -0.22)]
    pts = [(p[0], p[1]) for p in pts]
    # game (y, z): p[0] runs along the edge (y), p[1] is cutting depth (z); flip so the edge faces +Z
    bm = _extrude_poly([(p[0], -p[1]*-1) for p in pts][::-1], lambda p: max(0.03, 0.28*(1 - (p[1] + 0.5)/1.05)), plane='yz')
    return bm, 40

def m_hammerhead(): # chamfered striking head with flanges, axis along X
    prof = [(0, -0.5), (0.38, -0.5), (0.5, -0.42), (0.5, -0.2), (0.4, -0.14), (0.4, 0.14), (0.5, 0.2), (0.5, 0.42), (0.38, 0.5), (0, 0.5)]
    bm = lathe(prof, 14)
    for v in bm.verts: v.co = Vector((v.co.z, v.co.y, v.co.x))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return bm, 38

GEAR = {'horn': m_horn, 'ear': m_ear, 'feather': m_feather, 'wing': m_wing, 'pauldron': m_pauldron, 'helm': m_helm, 'tuft': m_tuft,
        'tail': m_tail, 'tailfox': m_tailfox, 'emb_star': m_emb_star, 'emb_shield': m_emb_shield, 'emb_bolt': m_emb_bolt, 'emb_chev': m_emb_chev,
        'collar': m_collar, 'cape_tatter': m_cape_tatter, 'blade': m_blade, 'kblade': m_kblade, 'leaf': m_leaf, 'axehead': m_axehead, 'hammerhead': m_hammerhead}

KIT = {'bbox': m_bbox, 'limb': m_limb, 'head': m_head, 'chest': m_chest, 'shard': m_shard,
       'ring': m_ring, 'dome': m_dome, 'cape': m_cape, 'spindle': m_spindle}

# ---- hair meshes: scalp cap with a real hairline, flat blade spikes, tapered locks ------------------------------------------------
def m_hcap():       # hair cap: dome whose rim follows a hairline (high at the forehead, dropping past the ears to the nape)
    prof = [(0.0, 1.00), (0.45, 1.10), (1.1, 1.50), (1.7, 1.62), (2.4, 1.84), (math.pi, 1.92)]
    def rim(phi):
        a = abs(phi)
        for (x0, y0), (x1, y1) in zip(prof, prof[1:]):
            if a <= x1: return y0 + (y1 - y0)*(a - x0)/(x1 - x0)
        return prof[-1][1]
    nth, nph = 12, 30; bm = bmesh.new(); outer = []; inner = []
    for i in range(nth + 1):
        orow = []; irow = []
        for j in range(nph):
            phi = -math.pi + 2*math.pi*j/nph; th = rim(phi)*i/nth
            bump = 1 + 0.035*math.sin(5*phi + 4*th) + 0.02*math.sin(11*phi - 3*th)
            d = Vector((math.sin(th)*math.sin(phi), -math.sin(th)*math.cos(phi), math.cos(th)))
            if i == 0: d = Vector((0, 0, 1))
            orow.append(bm.verts.new(d*0.5*bump)); irow.append(bm.verts.new(d*0.5*bump*0.9))
        outer.append(orow); inner.append(irow)
    fs = []
    for i in range(nth):
        for j in range(nph):
            k = (j + 1) % nph
            if i == 0:
                fs.append(bm.faces.new((outer[0][j], outer[1][j], outer[1][k])))
            else:
                fs.append(bm.faces.new((outer[i][j], outer[i+1][j], outer[i+1][k], outer[i][k])))
                fs.append(bm.faces.new((inner[i][k], inner[i+1][k], inner[i+1][j], inner[i][j])))
    for j in range(nph):
        k = (j + 1) % nph; fs.append(bm.faces.new((outer[nth][j], inner[nth][j], inner[nth][k], outer[nth][k])))
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return bm, 45

def m_spike():      # flat, blade-like hair spike: wide at the root, a hard point at the tip, a little S in it
    sec = []; N = 10
    for k in range(N + 1):
        t = k/N; w = 0.46*(1 - t)**0.8*(1 + 0.25*math.sin(math.pi*min(1, t*1.2))) ; th = 0.2*(1 - t)**0.9
        sec.append((0.07*math.sin(2*math.pi*t), 0.3*t*t, -0.5 + t, w if k < N else 0, th if k < N else 0))
    return _tube(sec, 6), 55

def m_lock():       # soft hair lock: round-ish root, flowing taper, tip curls
    sec = []; N = 10
    for k in range(N + 1):
        t = k/N; w = 0.42*(math.sin(math.pi*min(1, 0.45 + t*0.55))**0.9)*(1 - t)**0.45 ; th = 0.26*(1 - t*0.8)
        sec.append((0.1*math.sin(1.6*math.pi*t), 0.18*math.sin(math.pi*t*0.9), -0.5 + t, w if k < N else 0, th if k < N else 0))
    return _tube(sec, 8), 55

GEAR.update({'hcap': m_hcap, 'spike': m_spike, 'lock': m_lock})

# ---- whole-hairstyle meshes: ONE continuous shell per style (scalp cap + spikes/locks pulled out of the same surface) ------------------
# Authored in game space (x right, y up, z forward) and converted to Blender's (x, -z, y). One mesh unit = 0.744 world units in the game.
HW = 1.0 / 0.85   # lengths below are in world units; 0.85 trims them so tips stay inside the export range
def _g2b(p): return Vector((p[0], -p[2], p[1]))
def _hn(i, k):
    v = math.sin(i*127.1 + k*311.7)*43758.5453; return v - math.floor(v)

_RIM = [(0.0, 1.02), (0.45, 1.12), (1.1, 1.5), (1.7, 1.62), (2.4, 1.84), (math.pi, 1.92)]
def _rim(phi, shift=0.0):
    a = abs(phi)
    for (x0, y0), (x1, y1) in zip(_RIM, _RIM[1:]):
        if a <= x1: return y0 + (y1 - y0)*(a - x0)/(x1 - x0) + shift
    return _RIM[-1][1] + shift

def _flow(th, ph, lift, side):
    u = Vector((math.sin(th)*math.sin(ph), math.cos(th), math.sin(th)*math.cos(ph)))
    t = Vector((math.cos(th)*math.sin(ph), -math.sin(th), math.cos(th)*math.cos(ph)))
    s = Vector((math.cos(ph), 0, -math.sin(ph)))
    return t + u*lift + s*side

def _hair(spikes, rim_shift=0.0, nph=84, nrow=34, strip=None, rx=0.186):
    """spikes: (theta, phi, dir(game xyz), length_world, half_width_rad, power, bend(game xyz), bend_amount)"""
    C = Vector((0, 0.012, -0.012)); R = Vector((rx, rx*1.03, rx*1.02)); bm = bmesh.new(); grid = []
    roots = []
    for (th, ph, d, L, w, p, b, ba) in spikes:
        r = Vector((math.sin(th)*math.sin(ph), math.cos(th), math.sin(th)*math.cos(ph))); dd = Vector(d).normalized()
        roots.append((r, dd, L/HW, w, p, Vector(b), ba))
    def pos(th, ph):
        u = Vector((math.sin(th)*math.sin(ph), math.cos(th), math.sin(th)*math.cos(ph)))
        P = Vector((C.x + R.x*u.x, C.y + R.y*u.y, C.z + R.z*u.z))
        best = None
        for (r, dd, L, w, p, b, ba) in roots:
            ang = math.acos(max(-1, min(1, u.dot(r))))
            if ang < w:
                t = 1 - ang/w; h = L*(t**p)
                if best is None or h > best[0]: best = (h, dd, L, b, ba)
        if best:
            h, dd, L, b, ba = best; P = P + dd*h + b*(ba*(h/L)**2*L)
        return P
    for i in range(nrow + 1):
        row = []
        for j in range(nph):
            ph = -math.pi + 2*math.pi*j/nph; th = max(1e-4, _rim(ph, rim_shift)*i/nrow) if i else 1e-4
            P = pos(th, ph)
            if strip is not None and abs(R.x*math.sin(th)*math.sin(ph)) > strip: row.append(None); continue
            row.append(bm.verts.new(_g2b(P)))
        grid.append(row)
    for i in range(nrow):
        for j in range(nph):
            k = (j + 1) % nph; q = [grid[i][j], grid[i+1][j], grid[i+1][k], grid[i][k]]
            if any(v is None for v in q): continue
            vs = []
            for v in q:
                if v not in vs: vs.append(v)
            if len(vs) >= 3:
                try: bm.faces.new(vs)
                except ValueError: pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bm.normal_update(); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # make sure faces point away from the head centre
    for f in bm.faces:
        if f.normal.dot(f.calc_center_median() - Vector((0, 0, 0.0))) < 0: f.normal_flip()
    return bm

def _ring(n, th, ph0, step, dfn, Lfn, w, p, bend=(0, 0, 0), ba=0.0, skip_front=0.0, jit=0.0, k=0):
    out = []
    for j in range(n):
        ph = ph0 + j*step + (_hn(j, k)-0.5)*jit
        if skip_front and abs(((ph + math.pi) % (2*math.pi)) - math.pi) < skip_front: continue
        r = _hn(j, k + 3); out.append((th, ph, dfn(ph, r), Lfn(r), w, p, bend, ba))
    return out

def spiky_specs():
    S = []
    S += _ring(5, 0.28, 0.3, 1.2566, lambda ph, r: (math.sin(ph)*0.55, 1.0, math.cos(ph)*0.55 - 0.1), lambda r: 0.42 + 0.18*r, 0.40, 1.45, (0, 0, 0), 0, k=1)
    S += _ring(9, 0.62, 0.0, 0.698, lambda ph, r: (math.sin(ph), 0.75 + 0.3*r, math.cos(ph) - 0.1), lambda r: 0.36 + 0.15*r, 0.37, 1.45, (0, 0, 0), 0, jit=0.15, k=2)
    S += _ring(11, 0.98, 0.0, 0.571, lambda ph, r: (math.sin(ph), 0.25 + 0.25*r, math.cos(ph) - 0.1), lambda r: 0.32 + 0.13*r, 0.34, 1.4, (0, -1, 0), 0.35, skip_front=0.7, jit=0.2, k=3)
    S += _ring(12, 1.32, 0.95, 0.4, lambda ph, r: (math.sin(ph), -0.2 - 0.4*r, 0.9*math.cos(ph)), lambda r: 0.26 + 0.11*r, 0.3, 1.35, (0, -1, 0), 0.3, jit=0.15, k=4)
    S = [s for s in S if not (s[0] > 1.3 and s[1] > 5.4)]
    for j in range(-3, 4):   # bangs: spikes falling over the forehead
        r = _hn(j, 9); S.append((0.84 + abs(j)*0.03, j*0.3, (j*0.35, -0.6 - 0.15*r, 1.0), 0.23 + 0.07*r - abs(j)*0.012, 0.27, 1.35, (0, -1, 0), 0.45, ))
    for sd in (-1, 1):   # face-framing locks
        S.append((1.2, sd*1.12, (sd*0.35, -1.0, 0.5), 0.25, 0.22, 1.3, (0, -1, 0), 0.2)); S.append((1.25, sd*1.3, (sd*0.45, -1.0, 0.1), 0.23, 0.2, 1.3, (0, -1, 0), 0.2))
    return [s if len(s) == 8 else s + ((0, -1, 0), 0.45)[0:0] for s in S]

def _fix(S):
    return [s if len(s) == 8 else (s[0], s[1], s[2], s[3], s[4], s[5], (0, -1, 0), 0.45) for s in S]

def m_hair_spiky(): return _hair(_fix(spiky_specs()), nph=76, nrow=30), 65

def m_hair_short():
    S = []
    S += _ring(8, 0.42, 0.0, 0.785, lambda ph, r: _flow(0.42, ph, 0.12, 0.25), lambda r: 0.2 + 0.04*r, 0.43, 1.2, k=11)
    S += _ring(12, 0.86, 0.0, 0.5236, lambda ph, r: _flow(0.86, ph, 0.05, 0.15), lambda r: 0.17 + 0.04*r, 0.38, 1.2, skip_front=0.55, jit=0.15, k=12)
    for j in range(-3, 4): S.append((0.5 + abs(j)*0.05, j*0.3, _flow(0.5, j*0.3, 0.25, -j*0.55 + (0.3 if j == 0 else 0)), 0.25 - abs(j)*0.02, 0.32, 1.15, (0, -1, 0), 0.25))
    for sd in (-1, 1):
        for j in range(2): S.append((1.15, sd*(1.2 + j*0.4), _flow(1.15, sd*(1.2 + j*0.4), 0.1, 0), 0.17, 0.3, 1.15, (0, -1, 0), 0.1))
    return _hair(S, nph=64, nrow=24), 60

def m_hair_long():
    S = []
    S += _ring(8, 0.45, 0.0, 0.785, lambda ph, r: _flow(0.45, ph, 0.28, 0.2), lambda r: 0.24, 0.42, 1.2, k=21, jit=0.2)
    for j in range(-3, 4): S.append((0.5 + abs(j)*0.05, j*0.3, _flow(0.5, j*0.3, 0.4, -j*0.6 - (1 if j > 0 else -1 if j < 0 else 0)*0.2), 0.3, 0.3, 1.15, (0, -1, 0), 0.25))
    for sd in (-1, 1):
        for j in range(5): S.append((1.3, sd*(1.15 + j*0.33), (sd*0.12, -1.0, -0.1 - j*0.14), 0.5 + 0.14*_hn(j, 5) + (0.06 if j > 2 else 0), 0.36, 0.85, (sd, -0.5, -0.2), 0.12))
    for j in range(7): S.append((1.5, 2.45 + j*0.22, (0, -1.0, -0.3), 0.58 + 0.18*_hn(j, 6), 0.34, 0.85, (0, -1, 0), 0.1))
    return _hair(S, nph=72, nrow=28), 55

def m_hair_pony():
    S = []
    S += _ring(6, 0.45, 0.3, 1.05, lambda ph, r: _flow(0.45, ph, 0.3, 0.2), lambda r: 0.23, 0.43, 1.2, k=31)
    for j in range(-3, 4): S.append((0.5 + abs(j)*0.05, j*0.3, _flow(0.5, j*0.3, 0.4, -j*0.55), 0.27, 0.3, 1.15, (0, -1, 0), 0.25))
    S += _ring(9, 0.88, 0.0, 0.698, lambda ph, r: _flow(0.88, ph, 0.05, 0.12), lambda r: 0.18, 0.36, 1.2, skip_front=0.6, k=32)
    for (dx, L, w) in ((0.0, 0.72, 0.55), (0.3, 0.62, 0.4), (-0.3, 0.6, 0.4)):
        S.append((0.98, math.pi + dx*0.6, (dx*0.5, -0.65, -1.0), L, w, 0.62, (0, -1, 0), 0.5))
    return _hair(S, nph=72, nrow=28), 60

def m_hair_mohawk():
    S = []
    for j in range(9):
        f = j/8
        if f < 0.5: th = 1.1 - f*1.9; ph = 0.0; d = (0, 1.0, 0.45)
        else: th = (f - 0.5)*2.2 + 0.1; ph = math.pi; d = (0, 1.0, -0.45 - (f - 0.5)*0.8)
        S.append((th, ph, d, 0.34 + math.sin(f*math.pi)*0.2, 0.2, 1.3, (0, 0, 0), 0.0))
    return _hair(S, strip=0.04, nph=96, nrow=34), 60

GEAR.update({'hair_spiky': m_hair_spiky, 'hair_short': m_hair_short, 'hair_long': m_hair_long, 'hair_pony': m_hair_pony, 'hair_mohawk': m_hair_mohawk})

KIT.update(GEAR)

def export(bm, smooth_deg):
    """Indexed mesh, positions and normals converted to game space, area-weighted per-corner smoothing."""
    bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.normal_update()
    cos_t = math.cos(math.radians(smooth_deg)); index = {}; P = []; N = []; I = []
    for f in bm.faces:
        tri = []
        for l in f.loops:
            v = l.vert; n = Vector((0, 0, 0))
            for g in v.link_faces:
                if f.normal.dot(g.normal) >= cos_t: n += g.normal * g.calc_area()
            if n.length < 1e-9: n = f.normal.copy()
            n.normalize()
            gp = (v.co.x, v.co.z, -v.co.y); gn = (n.x, n.z, -n.y)
            key = tuple(round(c, 4) for c in gp) + tuple(round(c, 2) for c in gn)
            if key not in index: index[key] = len(P); P.append(gp); N.append(gn)
            tri.append(index[key])
        I.extend(tri)
    return P, N, I

def b64(fmt, vals): return base64.b64encode(struct.pack('<%d%s' % (len(vals), fmt), *vals)).decode()

def run(preview=True):
    out = {}; stats = []
    if preview:
        for o in [o for o in bpy.data.objects if o.name.startswith('SBF_')]: bpy.data.objects.remove(o, do_unlink=True)
    for k, (name, fn) in enumerate(KIT.items()):
        bm, sm = fn()
        if preview:   # keep a copy in the scene so it can be inspected
            me = bpy.data.meshes.new('SBF_' + name); b2 = bm.copy(); b2.to_mesh(me); b2.free()
            ob = bpy.data.objects.new('SBF_' + name, me); bpy.context.scene.collection.objects.link(ob)
            ob.location = (k*1.4, 0, 0.5); me.shade_smooth()
        P, N, I = export(bm, sm); bm.free()
        flat_p = [round(c*32767/0.8) for p in P for c in p]; flat_n = [round(c*127) for n in N for c in n]
        out[name] = {'p': b64('h', flat_p), 'n': b64('b', flat_n), 'i': b64('H', I)}
        stats.append((name, len(P), len(I)//3))
    js = '// Generated by blender/make_sbf_meshes.py. Positions are int16 (x32767/0.8), normals int8, indices uint16.\nwindow.SBF_MESHES = ' + json.dumps(out, separators=(',', ':')) + ';\n'
    with open(OUT_PATH, 'w') as fh: fh.write(js)
    return stats, len(js)

if __name__ == '__main__' or True:
    print(run())
