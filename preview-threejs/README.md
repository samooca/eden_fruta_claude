# Pré-visualizador Three.js — blocos de animação do comercial Éden

Página estática que toca no navegador (inclusive celular) as blocagens exportadas do Blender.
Publicada como artifact "Prévia Éden 3D" no claude.ai.

- `index.html` — viewer: seletor de bloco, câmera da cena 16:9, recorte 9:16, órbita livre, play/scrub por frame, velocidade, guia 9:16. Erros aparecem na tela.
- `vendor/three-eden.js` — Three.js 0.170.0 + GLTFLoader + OrbitControls em um arquivo local (sem CDN).
- `modelos/<cena>.gltf.json` — cena estática (glTF com buffers embutidos, JSON válido).
- `modelos/<cena>.anim.json` — animação amostrada frame a frame no Blender: matrizes de mundo, visibilidade, câmera ativa (marcadores), lente, shape keys e geometria de curvas que mudam de forma.
- `tools/exportar_cena.py` — exportador (não altera o `.blend`). `tools/gerar_lista.py` — gera `modelos/cenas.json`.

## Atualizar ou adicionar um bloco

```
cd preview-threejs
python -I tools/exportar_cena.py <caminho>/cena-03_v003.blend modelos/cena-03_v003
python -I tools/gerar_lista.py
# rebuild da biblioteca (só se mudar a versão do Three.js):
# npm i three@0.170.0 esbuild && npx esbuild tools/entry.js --bundle --minify --format=iife --global-name=THREE --outfile=vendor/three-eden.js
```
Depois republicar a página. `python` = Python 3.13 com `pip install bpy` (5.3), ou Blender:
`blender --background --factory-startup --disable-autoexec X.blend --python tools/exportar_cena.py -- modelos/X`.

Limitações: cores vêm da cor de viewport dos materiais provisórios; luzes do Blender não são exportadas (a página usa luz própria); guias (objetos/coleções com "GUIA") ficam fora e a guia 9:16 é desenhada pela página.
