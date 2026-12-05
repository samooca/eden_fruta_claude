"""Gera modelos/cenas.json a partir dos *.anim.json presentes em modelos/.
Uso: python -I tools/gerar_lista.py   (rodar dentro de preview-threejs/)"""
import json, glob, os, re
itens = []
for a in sorted(glob.glob('modelos/*.anim.json')):
    cid = os.path.basename(a)[:-len('.anim.json')]
    d = json.load(open(a, encoding='utf-8'))
    m = re.match(r'cena-(\d+)_v(\d+)', cid)
    titulo = f'Cena {m[1]} · v{m[2]}' if m else cid
    estado = d.get('estado', '')
    estado_limpo = re.sub(r'\s*\(.*?\)|;\s*nao e arte final', '', estado, flags=re.I)
    desc = re.sub(r'^Blocagem( provisoria)?( da)?( cena \d+( v\d+)?)?:?\s*', '', estado_limpo, flags=re.I).strip(' ;')
    if not desc and 'superwide' in d.get('temporal', ''):
        desc = 'POV e corte para superwide'
    itens.append({'id': cid, 'titulo': titulo + (f' — {desc}' if desc and len(desc) < 60 else ''),
                  'cena': f'modelos/{cid}.gltf.json', 'anim': f'modelos/{cid}.anim.json',
                  'origem': f'cenas/{cid}.blend', 'frames': [d['frame_inicio'], d['frame_fim']], 'fps': d['fps'],
                  'estado': estado, 'temporal': d.get('temporal', '')})
json.dump(itens, open('modelos/cenas.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('\n'.join(i['titulo'] for i in itens))
