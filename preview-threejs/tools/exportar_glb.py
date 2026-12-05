"""Exporta um .blend de cena para glTF (animacao + camera) para o pre-visualizador Three.js.

Nao altera o .blend de origem (abre, exporta, nao salva).
Uso (bpy como modulo):  python -I tools/exportar_glb.py <cena.blend> <saida.glb | saida.gltf.json>
Uso (Blender):          blender --background --factory-startup --disable-autoexec <cena.blend> --python tools/exportar_glb.py -- <saida.glb | saida.gltf.json>
Saida .gltf.json = glTF embutido (JSON valido), formato usado pela pagina publicada.
Objetos com hide_render (ex.: GUIA_central_9x16_NAO_RENDERIZAR) ficam fora; a guia 9:16 e redesenhada na pagina.
"""
import sys, json
import bpy

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
if len(args) == 2:
    bpy.ops.wm.open_mainfile(filepath=args[0], load_ui=False)
out = args[-1]

scene = bpy.context.scene
# Materiais provisorios usam a cor de viewport (Solid). Copia essa cor para o Base Color
# somente em memoria e somente quando o Base Color esta no padrao cinza (0.8).
for m in bpy.data.materials:
    for n in (m.node_tree.nodes if m.node_tree else []):
        if n.type == 'BSDF_PRINCIPLED':
            bc = n.inputs['Base Color']
            if not bc.is_linked and all(abs(v - 0.8) < 1e-4 for v in bc.default_value[:3]):
                bc.default_value = m.diffuse_color
for o in bpy.data.objects:
    o.select_set(o.name in scene.objects and not o.hide_render)

glb = out if out.endswith('.glb') else out + '.tmp.glb'
bpy.ops.export_scene.gltf(
    filepath=glb, export_format='GLB', use_selection=True,
    export_cameras=True, export_lights=True, export_animations=True,
    export_animation_mode='SCENE', export_force_sampling=True,
    export_frame_range=True, export_anim_slide_to_zero=True, export_apply=True, export_yup=True,
    export_extras=True,
)
if glb != out:
    # GLB -> glTF com buffer embutido em data URI (JSON valido, servido como .json).
    import os, struct, base64
    raw = open(glb, 'rb').read()
    jlen = struct.unpack('<I', raw[12:16])[0]
    gltf = json.loads(raw[20:20 + jlen])
    blen = struct.unpack('<I', raw[20 + jlen:24 + jlen])[0]
    binary = raw[28 + jlen:28 + jlen + blen]
    gltf['buffers'][0]['uri'] = 'data:application/octet-stream;base64,' + base64.b64encode(binary).decode()
    with open(out, 'w') as f:
        json.dump(gltf, f, separators=(',', ':'))
    os.remove(glb)
cam = scene.camera
meta = {
    'arquivo': bpy.path.basename(bpy.data.filepath),
    'camera': cam.name, 'lente_mm': cam.data.lens, 'sensor_mm': cam.data.sensor_width,
    'sensor_fit': cam.data.sensor_fit,
    'frame_inicio': scene.frame_start, 'frame_fim': scene.frame_end, 'fps': scene.render.fps,
    'resolucao': [scene.render.resolution_x, scene.render.resolution_y],
    'estado': scene.get('estado', ''), 'temporal': scene.get('temporal', ''),
}
print('META', json.dumps(meta, ensure_ascii=False))
