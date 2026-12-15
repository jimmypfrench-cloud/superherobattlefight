#!/usr/bin/env python3
"""Builds the one-piece hairstyle meshes (hair_short, hair_spiky, hair_long, hair_pony, hair_mohawk) and patches them into a sbf_meshes.js.
Usage: hair_gen.py in_meshes.js out_meshes.js
Each style is a single shell: a scalp dome with a hairline, with spikes/locks pulled out of the same surface and blended smoothly."""
import sys, json, base64, struct, math
import numpy as np

def hn(i, k):
    v = math.sin(i*127.1 + k*311.7)*43758.5453; return v - math.floor(v)

RIM = [(0.0, 1.0), (0.45, 1.1), (1.1, 1.5), (1.7, 1.62), (2.4, 1.84), (math.pi, 1.92)]
def rim(phi, shift=0.0):
    a = abs(phi)
    for (x0, y0), (x1, y1) in zip(RIM, RIM[1:]):
        if a <= x1: return y0 + (y1 - y0)*(a - x0)/(x1 - x0) + shift
    return RIM[-1][1] + shift

def uvec(th, ph): return np.array([math.sin(th)*math.sin(ph), math.cos(th), math.sin(th)*math.cos(ph)])
def flow(th, ph, lift=0.0, side=0.0):
    u = uvec(th, ph); t = np.array([math.cos(th)*math.sin(ph), -math.sin(th), math.cos(th)*math.cos(ph)]); s = np.array([math.cos(ph), 0, -math.sin(ph)])
    return t + u*lift + s*side

def spike(th, ph, d, L, w, p=1.3, bend=(0, -1, 0), ba=0.3):
    return dict(r=uvec(th, ph), d=np.array(d, float)/np.linalg.norm(d), L=L, w=w, p=p, b=np.array(bend, float), ba=ba)

def build(spikes, R=(0.205, 0.215, 0.21), C=(0, 0.01, -0.012), nph=72, nrow=30, shift=0.0, strip=None, bump=0.02, k=4.0):
    R = np.array(R); C = np.array(C)
    ph = np.linspace(-math.pi, math.pi, nph, endpoint=False)
    th = np.array([[0.0 if i == 0 else rim(p, shift)*i/nrow for p in ph] for i in range(nrow + 1)])
    PH = np.broadcast_to(ph, th.shape)
    U = np.stack([np.sin(th)*np.sin(PH), np.cos(th), np.sin(th)*np.cos(PH)], -1)
    rad = 1 + bump*np.sin(5*PH + 4*th) + bump*0.6*np.sin(11*PH - 3*th)
    P = C + U*R*rad[..., None]
    num = np.zeros_like(P); den = np.zeros(th.shape)
    for s in spikes:
        ang = np.arccos(np.clip(U @ s['r'], -1, 1)); t = np.clip(1 - ang/s['w'], 0, 1); h = s['L']*t**s['p']
        wgt = (h/ s['L'])**k
        v = s['d']*h[..., None] + s['b']*(s['ba']*(h**2/s['L']))[..., None]
        num += v*wgt[..., None]; den += wgt
    m = den > 1e-9; P[m] += num[m]/den[m][..., None]
    # indices (game space); row 0 is a single pole vertex
    verts = []; idx = {}
    def vid(i, j):
        key = (0, 0) if i == 0 else (i, j % nph)
        if key not in idx:
            idx[key] = len(verts); verts.append(P[i, j % nph])
        return idx[key]
    keep = np.ones(th.shape, bool)
    if strip is not None: keep = np.abs(P[..., 0]) <= strip
    tris = []
    for i in range(nrow):
        for j in range(nph):
            a, b, c, d = (i, j), (i+1, j), (i+1, (j+1) % nph), (i, (j+1) % nph)
            if not (keep[a] and keep[b] and keep[c] and keep[d]): continue
            A, B, Cc, D = vid(*a), vid(*b), vid(*c), vid(*d)
            if i == 0: tris.append((A, B, Cc))
            else: tris += [(A, B, Cc), (A, Cc, D)]
    V = np.array(verts); T = np.array(tris)
    # orient faces away from the head centre, then smooth normals
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); cen = V[T].mean(1) - C
    flip = (fn*cen).sum(1) < 0; T[flip] = T[flip][:, ::-1]; fn[flip] *= -1
    N = np.zeros_like(V)
    for q in range(3): np.add.at(N, T[:, q], fn)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    return V, N, T

def sp(*a, **k): return spike(*a, **k)
def ring(n, th, ph0, step, dfn, Lfn, w, p=1.3, bend=(0, -1, 0), ba=0.3, skip_front=0.0, jit=0.0, k=0, wfn=None):
    out = []
    for j in range(n):
        ph = ph0 + j*step + (hn(j, k) - 0.5)*jit
        if skip_front and abs(((ph + math.pi) % (2*math.pi)) - math.pi) < skip_front: continue
        r = hn(j, k + 3); out.append(spike(th, ph, dfn(ph, r), Lfn(r), wfn(r) if wfn else w, p, bend, ba))
    return out

def style_spiky():
    S = []
    # chunky, heavy spikes: wide at the root, a hard point, grouped the way the anime hair is drawn
    S += ring(6, 0.30, 0.2, 1.047, lambda ph, r: (math.sin(ph)*0.5, 1.0, math.cos(ph)*0.5 - 0.1), lambda r: 0.34 + 0.12*r, 0.52, 1.25, (0, 0, 0), 0, k=1)
    S += ring(10, 0.72, 0.0, 0.628, lambda ph, r: (math.sin(ph), 0.55 + 0.3*r, math.cos(ph) - 0.15), lambda r: 0.30 + 0.1*r, 0.42, 1.25, (0, -1, 0), 0.25, jit=0.15, k=2)
    S += ring(11, 1.08, 0.0, 0.571, lambda ph, r: (math.sin(ph), 0.1 + 0.25*r, math.cos(ph) - 0.15), lambda r: 0.27 + 0.1*r, 0.38, 1.25, (0, -1, 0), 0.4, skip_front=0.75, jit=0.2, k=3)
    S += ring(9, 1.4, 1.0, 0.5, lambda ph, r: (math.sin(ph), -0.35 - 0.4*r, 0.8*math.cos(ph)), lambda r: 0.22 + 0.08*r, 0.34, 1.2, (0, -1, 0), 0.35, jit=0.15, k=4)
    S = [s for s in S if not (np.arccos(np.clip(s['r'][1], -1, 1)) > 1.3 and math.atan2(s['r'][0], s['r'][2]) > 0 and False)]
    for j in range(-2, 3):   # bangs: a few chunky points over the forehead
        r = hn(j, 9); S.append(spike(0.9, j*0.42, (j*0.3, -0.55 - 0.1*r, 1.0), 0.2 + 0.06*r - abs(j)*0.012, 0.38, 1.1, (0, -1, 0), 0.5))
    for sd in (-1, 1):
        S.append(spike(1.25, sd*1.15, (sd*0.3, -1.0, 0.5), 0.22, 0.3, 1.1, (0, -1, 0), 0.25)); S.append(spike(1.3, sd*1.5, (sd*0.5, -1.0, -0.1), 0.2, 0.28, 1.1, (0, -1, 0), 0.25))
    return build(S, nph=84, nrow=34, k=7.0)

def style_short():
    S = []
    # a rounded quiff plus soft, wide clumps
    S.append(spike(0.5, 0.0, (0, 0.8, 1.0), 0.09, 0.95, 0.8, (0, 0, 1), 0.4))
    S += ring(7, 0.5, 0.3, 0.9, lambda ph, r: flow(0.5, ph, 0.25, 0.25), lambda r: 0.11 + 0.03*r, 0.5, 0.9, (0, -1, 0), 0.25, k=11)
    S += ring(10, 0.92, 0.0, 0.628, lambda ph, r: flow(0.92, ph, 0.05, 0.12), lambda r: 0.1 + 0.03*r, 0.46, 0.9, (0, -1, 0), 0.2, skip_front=0.6, k=12)
    for j in range(-2, 3): S.append(spike(0.62, j*0.4, flow(0.62, j*0.4, 0.3, -j*0.5), 0.17 - abs(j)*0.015, 0.36, 0.95, (0, -1, 0), 0.35))
    for sd in (-1, 1): S.append(spike(1.15, sd*1.25, flow(1.15, sd*1.25, 0.05, 0), 0.1, 0.4, 0.9, (0, -1, 0), 0.15))
    return build(S, nph=64, nrow=26, k=2.5)

def style_long():
    S = []
    S.append(spike(0.5, 0.0, (0, 0.6, 1.0), 0.07, 0.95, 0.8, (0, 0, 1), 0.3))
    S += ring(7, 0.5, 0.3, 0.9, lambda ph, r: flow(0.5, ph, 0.25, 0.25), lambda r: 0.1, 0.5, 0.9, k=21)
    for j in range(-2, 3): S.append(spike(0.62, j*0.4, flow(0.62, j*0.4, 0.3, -j*0.9 - (0.3 if j else 0)), 0.2, 0.36, 0.95, (0, -1, 0), 0.3))
    for sd in (-1, 1):
        for j in range(4): S.append(spike(1.32, sd*(1.2 + j*0.42), (sd*0.1, -1.0, -0.12 - j*0.12), 0.42 + 0.12*hn(j, 5), 0.46, 0.8, (sd, -0.6, -0.1), 0.1))
    for j in range(6): S.append(spike(1.5, 2.4 + j*0.28, (0, -1, -0.3), 0.5 + 0.15*hn(j, 6), 0.46, 0.8, (0, -1, 0), 0.1))
    return build(S, nph=72, nrow=28, k=2.5)

def style_pony():
    S = []
    S.append(spike(0.5, 0.0, (0, 0.8, 1.0), 0.09, 0.95, 0.8, (0, 0, 1), 0.4))
    S += ring(6, 0.5, 0.3, 1.05, lambda ph, r: flow(0.5, ph, 0.25, 0.25), lambda r: 0.11, 0.5, 0.9, k=31)
    for j in range(-2, 3): S.append(spike(0.62, j*0.4, flow(0.62, j*0.4, 0.3, -j*0.5), 0.17 - abs(j)*0.015, 0.36, 0.95, (0, -1, 0), 0.35))
    S += ring(9, 0.92, 0.0, 0.698, lambda ph, r: flow(0.92, ph, 0.05, 0.12), lambda r: 0.1, 0.46, 0.9, skip_front=0.6, k=32)
    for (dx, L, w) in ((0.0, 0.5, 0.62), (0.34, 0.42, 0.5), (-0.34, 0.42, 0.5), (0.17, 0.46, 0.5), (-0.17, 0.46, 0.5)):
        S.append(spike(0.95, math.pi + dx*0.5, (dx*0.35, -0.85, -0.65), L, w, 0.5, (0, -1, 0), 0.7))
    return build(S, nph=72, nrow=28, k=2.5)

def style_mohawk():
    S = []
    for j in range(9):
        f = j/8
        if f < 0.5: th = 1.1 - f*1.9; ph = 0.0; d = (0, 1.0, 0.25)
        else: th = (f - 0.5)*2.2 + 0.1; ph = math.pi; d = (0, 1.0, -0.25 - (f - 0.5)*0.5)
        S.append(spike(th, ph, d, 0.28 + math.sin(f*math.pi)*0.16, 0.26, 1.2, (0, 0, 0), 0))
    return build(S, strip=0.05, nph=72, nrow=30, k=3.0)

STYLES = {'hair_short': style_short, 'hair_spiky': style_spiky, 'hair_long': style_long, 'hair_pony': style_pony, 'hair_mohawk': style_mohawk}

def b64(fmt, vals): return base64.b64encode(struct.pack('<%d%s' % (len(vals), fmt), *vals)).decode()
def encode(V, N, T):
    assert np.abs(V).max() < 0.79, np.abs(V).max()
    return {'p': b64('h', np.round(V.reshape(-1)*32767/0.8).astype(int).tolist()), 'n': b64('b', np.round(N.reshape(-1)*127).astype(int).tolist()), 'i': b64('H', T.reshape(-1).astype(int).tolist())}

if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    t = open(src).read(); a = t.index('{'); b = t.rindex('}') + 1
    d = json.loads(t[a:b])
    for name, fn in STYLES.items():
        V, N, T = fn(); d[name] = encode(V, N, T); print(name, len(V), len(T), 'max', np.abs(V).max().round(2))
    open(dst, 'w').write(t[:a] + json.dumps(d, separators=(',', ':')) + t[b:])
