"""Exporta um .blend de blocagem para o pre-visualizador Three.js.

Gera dois arquivos JSON (servidos como .json pela pagina publicada):
  <saida>.gltf.json  cena estatica (glTF com buffers e texturas embutidos)
  <saida>.anim.json  animacao amostrada frame a frame no Blender: matrizes de mundo,
                     visibilidade (hide_render), camera ativa (marcadores), lente,
                     shape keys e bevel_factor_end de curvas.
Amostrar no Blender cobre o que o glTF nao leva (visibilidade, troca de camera, lente animada,
drivers, restricoes). O .blend de origem nao e alterado: o script abre, altera em memoria e nao salva.

Uso (bpy como modulo):  python -I exportar_cena.py <cena.blend> <saida_sem_extensao>
Uso (Blender):          blender --background --factory-startup --disable-autoexec <cena.blend> --python exportar_cena.py -- <saida_sem_extensao>
"""
import sys, json, math, os, struct, base64
import bpy
from mathutils import Matrix

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
if len(args) == 2:
    bpy.ops.wm.open_mainfile(filepath=args[0], load_ui=False)
out = args[-1]

scene = bpy.context.scene
F0, F1, FPS = scene.frame_start, scene.frame_end, scene.render.fps / scene.render.fps_base
RX, RY = scene.render.resolution_x * scene.render.pixel_aspect_x, scene.render.resolution_y * scene.render.pixel_aspect_y
ASPECT = RX / RY
C = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))  # Blender Z-up -> glTF Y-up
CI = C.inverted()


def is_guide(o):
    return 'GUIA' in o.name.upper() or any('GUIA' in c.name.upper() for c in o.users_collection)


objs = [o for o in scene.objects if not is_guide(o) and o.type in {'MESH', 'CURVE', 'FONT', 'EMPTY', 'SURFACE', 'META'}]
cams = [o for o in scene.objects if o.type == 'CAMERA']
markers = sorted([(m.frame, m.camera.name) for m in scene.timeline_markers if m.camera], key=lambda x: x[0])


def vfov(cam):
    d = cam.data
    fit = d.sensor_fit
    if fit == 'AUTO':
        fit = 'HORIZONTAL' if ASPECT >= 1 else 'VERTICAL'
    if fit == 'HORIZONTAL':
        h = d.sensor_width / ASPECT
    else:
        h = d.sensor_height
    return math.degrees(2 * math.atan(h / 2 / d.lens))


def flat(m):
    return [round(m[r][c], 5) for c in range(4) for r in range(4)]  # coluna-major (Three.js Matrix4.fromArray)


def active_cam(f):
    name = scene.camera.name if scene.camera else (cams[0].name if cams else None)
    for fr, n in markers:
        if fr <= f:
            name = n
    return name


curves = [o for o in objs if o.type == 'CURVE']
geo_types = {'CURVE', 'FONT', 'SURFACE', 'META'}


def eval_geo(o):
    """Malha avaliada no espaco local, ja em Y-up: (posicoes, indices) ou None."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    m = ev.to_mesh()
    if m is None or not len(m.vertices):
        ev.to_mesh_clear()
        return None
    m.calc_loop_triangles()
    pos = [round(v, 4) for x, y, z in (v.co for v in m.vertices) for v in (x, z, -y)]
    idx = [i for t in m.loop_triangles for i in t.vertices]
    ev.to_mesh_clear()
    return pos, idx
keyed = [(o, kb.name) for o in objs if o.type == 'MESH' and o.data.shape_keys
         for kb in o.data.shape_keys.key_blocks[1:]]

# ---------- Amostragem ----------
raw = {'mat': {o.name: [] for o in objs}, 'vis': {o.name: [] for o in objs},
       'cam': {c.name: [] for c in cams}, 'fov': {c.name: [] for c in cams},
       'bevel': {o.name: [] for o in curves}, 'geo': {o.name: [] for o in objs if o.type in geo_types}, 'morph': {f'{o.name}|{k}': [] for o, k in keyed}, 'active': []}
for f in range(F0, F1 + 1):
    scene.frame_set(f)
    for o in objs:
        raw['mat'][o.name].append(flat(C @ o.matrix_world @ CI))
        raw['vis'][o.name].append(0 if o.hide_render else 1)
    for c in cams:
        raw['cam'][c.name].append(flat(C @ c.matrix_world))
        raw['fov'][c.name].append(round(vfov(c), 4))
    for o in curves:
        raw['bevel'][o.name].append(round(o.data.bevel_factor_end, 4))
    for name, seq in raw['geo'].items():
        seq.append(eval_geo(scene.objects[name]))
    for o, k in keyed:
        raw['morph'][f'{o.name}|{k}'].append(round(o.data.shape_keys.key_blocks[k].value, 4))
    raw['active'].append(active_cam(f))

const = lambda seq: all(v == seq[0] for v in seq)
# Curvas/textos que mudam de forma (bevel, shape key de curva): geometria propria por frame,
# guardada so quando muda; ficam fora do glTF.
deform = {n: seq for n, seq in raw['geo'].items() if not const(seq)}


def mat_color(o):
    m = o.active_material
    if not m:
        return [0.6, 0.6, 0.6]
    for n in (m.node_tree.nodes if m.node_tree else []):
        if n.type == 'BSDF_PRINCIPLED' and not n.inputs['Base Color'].is_linked:
            c = list(n.inputs['Base Color'].default_value[:3])
            if not all(abs(v - 0.8) < 1e-4 for v in c):
                return [round(v, 4) for v in c]
    return [round(v, 4) for v in m.diffuse_color[:3]]


geometrias = {}
for n, seq in deform.items():
    frames, last = {}, object()
    for i, g in enumerate(seq):
        if g != last:
            frames[i] = None if g is None else ({'p': g[0], 'i': g[1]} if last is None or not isinstance(last, tuple) or g[1] != last[1] else {'p': g[0]})
            last = g
    geometrias[n] = {'cor': mat_color(scene.objects[n]), 'estados': frames}
anim = {
    'frame_inicio': F0, 'frame_fim': F1, 'fps': FPS, 'aspect': ASPECT,
    'objetos': [o.name for o in objs],
    'matriz': {n: s for n, s in raw['mat'].items() if not const(s) or n in deform},
    'oculto_sempre': [n for n, s in raw['vis'].items() if const(s) and s[0] == 0],
    'visivel': {n: s for n, s in raw['vis'].items() if not const(s)},
    'cameras': {c.name: {'matriz': raw['cam'][c.name] if not const(raw['cam'][c.name]) else [raw['cam'][c.name][0]],
                         'fov': raw['fov'][c.name] if not const(raw['fov'][c.name]) else [raw['fov'][c.name][0]],
                         'near': c.data.clip_start, 'far': c.data.clip_end,
                         'shift': [c.data.shift_x, c.data.shift_y]} for c in cams},
    'camera_ativa': raw['active'] if not const(raw['active']) else [raw['active'][0]],
    'bevel': {n: s for n, s in raw['bevel'].items() if not const(s)},
    'morph': {n: s for n, s in raw['morph'].items() if not const(s)},
    'geometria': geometrias,
    'marcadores': [(m.frame, m.name) for m in sorted(scene.timeline_markers, key=lambda m: m.frame)],
    'estado': scene.get('estado', ''), 'temporal': scene.get('temporal', ''),
}

# ---------- Cena estatica (em memoria) ----------
scene.frame_set(F0)
for o in objs:
    if o.animation_data:
        o.animation_data_clear()  # a animacao ja foi amostrada; evita que o export reavalie fcurves
    o.hide_viewport = False
    o.hide_set(False)
    o.hide_render = False
for o in curves:
    if o.data.animation_data:
        o.data.animation_data_clear()
    o.data.bevel_factor_start, o.data.bevel_factor_end = 0.0, 1.0
for key in bpy.data.shape_keys:
    if key.animation_data:
        key.animation_data_clear()
    for kb in key.key_blocks[1:]:
        kb.value = 0.0
for lc in bpy.context.view_layer.layer_collection.children:
    lc.exclude = False
for c in bpy.data.collections:
    c.hide_viewport = False
    c.hide_render = False
# Materiais provisorios: cor de viewport vira Base Color quando este esta no cinza padrao.
for m in bpy.data.materials:
    for n in (m.node_tree.nodes if m.node_tree else []):
        if n.type == 'BSDF_PRINCIPLED':
            bc = n.inputs['Base Color']
            if not bc.is_linked and all(abs(v - 0.8) < 1e-4 for v in bc.default_value[:3]):
                bc.default_value = m.diffuse_color
# Texturas grandes reduzidas para o celular (so em memoria).
for img in bpy.data.images:
    if img.size[0] > 1024 or img.size[1] > 1024:
        s = 1024 / max(img.size)
        img.scale(max(1, int(img.size[0] * s)), max(1, int(img.size[1] * s)))

bpy.context.view_layer.update()
for o in scene.objects:
    o.select_set(False)
for o in objs:
    if o.name not in deform:
        o.select_set(True)
glb = out + '.tmp.glb'
bpy.ops.export_scene.gltf(
    filepath=glb, export_format='GLB', use_selection=True,
    export_cameras=False, export_lights=False, export_animations=False,
    export_apply=True, export_yup=True, export_extras=False, export_morph=True,
    export_image_format='AUTO',
)
raw_glb = open(glb, 'rb').read()
os.remove(glb)
jlen = struct.unpack('<I', raw_glb[12:16])[0]
gltf = json.loads(raw_glb[20:20 + jlen])
blen = struct.unpack('<I', raw_glb[20 + jlen:24 + jlen])[0]
binary = raw_glb[28 + jlen:28 + jlen + blen]
gltf['buffers'][0]['uri'] = 'data:application/octet-stream;base64,' + base64.b64encode(binary).decode()
with open(out + '.gltf.json', 'w') as f:
    json.dump(gltf, f, separators=(',', ':'))
w = world = scene.world
bg = [0.05, 0.05, 0.05]
if w and w.node_tree:
    for n in w.node_tree.nodes:
        if n.type == 'BACKGROUND' and not n.inputs[0].is_linked:
            bg = list(n.inputs[0].default_value[:3])
elif w:
    bg = list(w.color)
anim['fundo'] = [round(v, 4) for v in bg]
with open(out + '.anim.json', 'w') as f:
    json.dump(anim, f, separators=(',', ':'), ensure_ascii=False)
print('CENA_OK', out, 'objetos', len(objs), 'animados', len(anim['matriz']), 'vis', len(anim['visivel']),
      'cameras', list(anim['cameras']), 'trocas', len(set(raw['active'])), 'bytes', os.path.getsize(out + '.gltf.json'))
