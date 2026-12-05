# Pré-visualizador Three.js — comercial Éden

Página estática que toca no navegador (inclusive celular) as animações de blocagem exportadas do Blender.

- `index.html` — viewer Three.js 0.170.0 (CDN jsDelivr): câmera da cena 16:9, recorte 9:16, órbita livre, play/scrub por frame, velocidade ¼×–1×, guia 9:16, abrir glTF local.
- `modelos/cenas.json` — lista de cenas exibidas no seletor.
- `modelos/*.gltf.json` — glTF com buffer embutido (JSON válido) exportado do `.blend`.
- `tools/exportar_glb.py` — exportador; não altera o `.blend` de origem.

## Adicionar ou atualizar uma cena

```
python -I tools/exportar_glb.py cenas/cena-01_v003.blend preview-threejs/modelos/cena-01_v003.gltf.json
# ou: blender --background --factory-startup --disable-autoexec cenas/cena-01_v003.blend --python preview-threejs/tools/exportar_glb.py -- preview-threejs/modelos/cena-01_v003.gltf.json
```

Depois, acrescentar a entrada em `modelos/cenas.json` e republicar a página.

Limitações: cores vêm da cor de viewport (Solid) dos materiais provisórios; luz de área do Blender não é exportada (a página usa luz própria); drivers não são exportados, por isso a guia 9:16 é redesenhada na página.
