# Blender: authors the 8 emotes as keyframed Bezier animation on a rig, previews them on a drivers-driven armature,
# then bakes every channel at 30 fps into window.SBF_EMOTES (the game plays these instead of its old sine formulas).
import os, bpy, math, json
from mathutils import Vector
OUT = os.environ.get('SBF_EMOTES_OUT', '/tmp/emotes.js'); FPS = 30
CH = ['armL_x', 'armL_z', 'armR_x', 'armR_z', 'elbowL', 'elbowR', 'legL', 'legR', 'kneeL', 'kneeR', 'lean', 'twist', 'roll']
for o in list(bpy.data.objects):
    if o.name.startswith('EMO_') or o.name == 'EmoArm': bpy.data.objects.remove(o, do_unlink=True)
for a in list(bpy.data.actions):
    if a.name.startswith('emo_'): bpy.data.actions.remove(a)
rig = bpy.data.objects.new('EMO_RIG', None); bpy.context.scene.collection.objects.link(rig); rig.location = (0, 3.5, 0)
for c in CH: rig[c] = 0.0
rig['armL_z'] = 0.14; rig['armR_z'] = 0.14
D = {}   # emote -> (duration, {channel: [(t, v), ...]})
def osc(t0, t1, period, lo, hi, phase_up=True):   # alternating extremes every half period: Bezier turns them into smooth waves
    out = []; t = t0; up = phase_up; h = period/2
    while t <= t1 + 1e-6: out.append((t, hi if up else lo)); up = not up; t += h
    return out
def ease_in(pts): return pts
D['wave'] = (2.6, {'armR_x': [(0, 0), (0.28, -2.9), (0.45, -2.7), (2.15, -2.7), (2.6, 0)], 'armR_z': [(0, 0.14), (0.3, 0.55), (2.15, 0.5), (2.6, 0.14)],
    'elbowR': [(0, 0.1), (0.3, 0.5)] + osc(0.5, 2.1, 0.62, 0.05, 0.95) + [(2.6, 0.1)], 'twist': [(0, 0), (0.4, -0.15), (2.2, -0.15), (2.6, 0)], 'armL_x': [(0, 0), (2.6, 0)], 'lean': [(0, 0), (0.3, -0.05), (2.3, -0.05), (2.6, 0)]})
b = 0.78; legs = osc(0, 5.0, b*2, -0.55, 0.55); legs2 = osc(0, 5.0, b*2, -0.55, 0.55, False)
D['dance'] = (5.0, {'legL': legs, 'legR': legs2, 'kneeL': osc(0, 5.0, b*2, 0.0, 1.1, False), 'kneeR': osc(0, 5.0, b*2, 0.0, 1.1),
    'armL_x': [(0, 0)] + osc(0.2, 4.8, b*2, -2.9, -1.9, False) + [(5.0, 0)], 'armR_x': [(0, 0)] + osc(0.2, 4.8, b*2, -2.9, -1.9) + [(5.0, 0)],
    'armL_z': [(0, 0.14), (0.4, 0.75), (4.6, 0.75), (5.0, 0.14)], 'armR_z': [(0, 0.14), (0.4, 0.75), (4.6, 0.75), (5.0, 0.14)],
    'elbowL': [(0, 0), (0.4, 0.5), (4.6, 0.5), (5.0, 0)], 'elbowR': [(0, 0), (0.4, 0.5), (4.6, 0.5), (5.0, 0)],
    'twist': [(0, 0)] + osc(0.4, 4.6, b*4, -0.5, 0.5) + [(5.0, 0)], 'roll': [(0, 0)] + osc(0.4, 4.6, b*4, -0.12, 0.12) + [(5.0, 0)], 'lean': [(0, 0)] + osc(0.4, 4.6, b, 0.05, 0.2) + [(5.0, 0)]})
D['flex'] = (3.0, {'armL_x': [(0, 0), (3.0, 0)], 'armR_x': [(0, 0), (3.0, 0)], 'armL_z': [(0, 0.14), (0.22, 1.7), (0.4, 1.45), (2.6, 1.45), (3.0, 0.14)], 'armR_z': [(0, 0.14), (0.22, 1.7), (0.4, 1.45), (2.6, 1.45), (3.0, 0.14)],
    'elbowL': [(0, 0.1), (0.22, 2.5), (0.4, 2.2), (2.6, 2.2), (3.0, 0.1)], 'elbowR': [(0, 0.1), (0.22, 2.5), (0.4, 2.2), (2.6, 2.2), (3.0, 0.1)],
    'lean': [(0, 0), (0.3, -0.12), (2.6, -0.12), (3.0, 0)], 'twist': [(0, 0), (0.5, 0)] + osc(0.5, 2.5, 0.4, -0.15, 0.15) + [(3.0, 0)]})
D['cheer'] = (3.0, {'armL_x': [(0, 0), (0.25, -3.2), (0.4, -3.0), (2.6, -3.0), (3.0, 0)], 'armR_x': [(0, 0), (0.25, -3.2), (0.4, -3.0), (2.6, -3.0), (3.0, 0)],
    'armL_z': [(0, 0.14), (0.3, 0.35)] + osc(0.5, 2.5, 0.7, 0.25, 0.5) + [(3.0, 0.14)], 'armR_z': [(0, 0.14), (0.3, 0.35)] + osc(0.5, 2.5, 0.7, 0.5, 0.25) + [(3.0, 0.14)],
    'elbowL': [(0, 0), (0.3, 0.15), (2.6, 0.15), (3.0, 0)], 'elbowR': [(0, 0), (0.3, 0.15), (2.6, 0.15), (3.0, 0)],
    'kneeL': [(0, 0), (0.3, 0.2)] + osc(0.3, 2.6, 0.7, 0.2, 0.65) + [(3.0, 0)], 'kneeR': [(0, 0), (0.3, 0.2)] + osc(0.3, 2.6, 0.7, 0.2, 0.65) + [(3.0, 0)], 'lean': [(0, 0), (0.3, -0.08), (2.6, -0.08), (3.0, 0)]})
D['taunt'] = (3.0, {'armR_x': [(0, 0), (0.35, -1.25), (2.6, -1.25), (3.0, 0)], 'armR_z': [(0, 0.14), (0.35, 0.25), (2.6, 0.25), (3.0, 0.14)], 'elbowR': [(0, 0.1), (0.35, 1.0)] + osc(0.55, 2.55, 0.8, 0.9, 2.0) + [(3.0, 0.1)],
    'armL_x': [(0, 0), (0.4, 0.2), (2.6, 0.2), (3.0, 0)], 'armL_z': [(0, 0.14), (0.4, 0.55), (2.6, 0.55), (3.0, 0.14)], 'elbowL': [(0, 0), (0.4, 0.2), (2.6, 0.2), (3.0, 0)],
    'lean': [(0, 0), (0.4, -0.15), (2.6, -0.15), (3.0, 0)], 'twist': [(0, 0), (0.4, 0.28), (2.6, 0.28), (3.0, 0)], 'roll': [(0, 0), (0.4, 0.1)] + osc(0.6, 2.6, 0.8, 0.04, 0.12) + [(3.0, 0)]})
D['salute'] = (2.6, {'armR_x': [(0, 0), (0.18, -2.35), (0.3, -2.2), (2.2, -2.2), (2.45, 0.05), (2.6, 0)], 'armR_z': [(0, 0.14), (0.2, 0.15), (2.3, 0.15), (2.6, 0.14)],
    'elbowR': [(0, 0.1), (0.18, 2.5), (0.3, 2.35), (2.2, 2.35), (2.45, 0.1)], 'lean': [(0, 0), (0.25, -0.07), (2.2, -0.07), (2.6, 0)], 'armL_x': [(0, 0), (2.6, 0)]})
lg = osc(0.2, 2.8, 0.39, 0.2, 0.36)
D['laugh'] = (3.0, {'lean': [(0, 0), (0.18, -0.18), (0.36, 0.3)] + lg[1:] + [(3.0, 0)], 'armL_x': [(0, 0), (0.3, 0.55), (2.7, 0.55), (3.0, 0)], 'armR_x': [(0, 0), (0.3, 0.55), (2.7, 0.55), (3.0, 0)],
    'armL_z': [(0, 0.14), (0.3, 0.3), (2.7, 0.3), (3.0, 0.14)], 'armR_z': [(0, 0.14), (0.3, 0.3), (2.7, 0.3), (3.0, 0.14)], 'elbowL': [(0, 0), (0.3, 1.5), (2.7, 1.5), (3.0, 0)], 'elbowR': [(0, 0), (0.3, 1.5), (2.7, 1.5), (3.0, 0)],
    'kneeL': [(0, 0), (0.3, 0.1), (2.7, 0.1), (3.0, 0)], 'kneeR': [(0, 0), (0.3, 0.1), (2.7, 0.1), (3.0, 0)]})
D['bow'] = (2.4, {'lean': [(0, 0), (0.22, -0.14), (0.95, 1.0), (1.55, 0.95), (2.15, -0.06), (2.4, 0)], 'armL_x': [(0, 0), (0.6, 0.35), (1.7, 0.3), (2.4, 0)], 'armR_x': [(0, 0), (0.5, -0.9), (1.0, -0.6), (1.7, -0.6), (2.15, 0.2), (2.4, 0)],
    'armR_z': [(0, 0.14), (0.5, 0.15), (1.7, 0.15), (2.4, 0.14)], 'armL_z': [(0, 0.14), (0.6, 0.25), (1.7, 0.25), (2.4, 0.14)], 'elbowR': [(0, 0.1), (0.5, 1.9), (1.0, 1.7), (1.7, 1.7), (2.2, 0.1)], 'elbowL': [(0, 0), (0.8, 0.8), (1.7, 0.8), (2.4, 0)]})
baked = {}; fcs = {}
for name, (dur, chans) in D.items():
    act = bpy.data.actions.new('emo_' + name); rig.animation_data_create(); rig.animation_data.action = act
    for c in CH: rig[c] = {'armL_z': 0.14, 'armR_z': 0.14}.get(c, 0.0)
    for c, pts in chans.items():
        for t, v in pts: rig[c] = v; rig.keyframe_insert('["%s"]' % c, frame=round(t*FPS) + 1, group=name)
    sc = bpy.context.scene; n = int(round(dur*FPS)) + 1; ch = {c: [] for c in chans}
    for f in range(n):
        sc.frame_set(f + 1)
        for c in chans: ch[c].append(round(float(rig[c]), 3))
    baked[name] = {'fps': FPS, 'n': n, 'ch': ch}
# preview armature: bones follow the rig's properties through drivers
arm = bpy.data.armatures.new('EmoArm'); ao = bpy.data.objects.new('EmoArm', arm); bpy.context.scene.collection.objects.link(ao); ao.name = 'EMO_ARM'; ao.location = rig.location
bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode='EDIT')
def bone(n, h, t, par=None):
    e = arm.edit_bones.new(n); e.head = Vector(h); e.tail = Vector(t)
    if par: e.parent = arm.edit_bones[par]; e.use_connect = False
    return e
bone('hips', (0, 0, 1.0), (0, 0, 1.1)); bone('spine', (0, 0, 1.1), (0, 0, 1.6), 'hips'); bone('head', (0, 0, 1.6), (0, 0, 1.85), 'spine')
for s, x in (('L', 0.3), ('R', -0.3)):
    bone('uarm' + s, (x, 0, 1.55), (x, 0, 1.25), 'spine'); bone('farm' + s, (x, 0, 1.25), (x, 0, 0.97), 'uarm' + s)
    bone('thigh' + s, (x/2, 0, 1.0), (x/2, 0, 0.55), 'hips'); bone('shin' + s, (x/2, 0, 0.55), (x/2, 0, 0.1), 'thigh' + s)
bpy.ops.object.mode_set(mode='POSE')
def drive(bn, axis, expr_prop, sign):
    pb = ao.pose.bones[bn]; pb.rotation_mode = 'XYZ'; fcv = pb.driver_add('rotation_euler', axis); d = fcv.driver; d.type = 'SCRIPTED'
    v = d.variables.new(); v.name = 'v'; v.targets[0].id = rig; v.targets[0].data_path = '["%s"]' % expr_prop; d.expression = ('-v' if sign < 0 else 'v')
for s in 'LR':
    drive('uarm' + s, 0, 'arm%s_x' % s, 1); drive('uarm' + s, 1, 'arm%s_z' % s, -1 if s == 'L' else 1); drive('farm' + s, 0, 'elbow' + s, -1)
    drive('thigh' + s, 0, 'leg' + s, 1); drive('shin' + s, 0, 'knee' + s, 1)
drive('spine', 0, 'lean', 1); drive('spine', 2, 'twist', 1); drive('spine', 1, 'roll', 1)
bpy.ops.object.mode_set(mode='OBJECT')
open(OUT, 'w').write('window.SBF_EMOTES = ' + json.dumps(baked, separators=(',', ':')) + ';\n')
print({k: (v['n'], len(v['ch'])) for k, v in baked.items()}, os.path.getsize(OUT))
