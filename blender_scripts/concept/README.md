# Concept renders: the Temple of the Serpent Fire

Procedural Blender scenes for the Khmer-temple version of Takshaka. Everything is
built from code: the temple kit, jungle, Takshaka and the guard blockouts. The
same pieces can later be exported to glTF for the Godot slice.

| File | What it holds |
| --- | --- |
| `kit.py` | Geometry builders: redented slabs, Khmer base mouldings, lotus-bud towers (`prasat`), galleries with pillars, balustered windows or bas-relief walls, stairs, seven-headed naga balustrades, sugar palms, forest trees, grass, strangler-fig roots, carved relief registers, Takshaka (body, cobra head, hood, diadem) and the five guard types |
| `scene.py` | Materials (weathered sandstone, laterite, relief, water, foliage, scales), the site layout (a compressed Angkor Wat), jungle scattering, sky, lights, Cycles and compositor settings |
| `render_shots.py` | The five camera setups |

## Running

Blender 5.1 as a Python module (Python 3.13):

```bash
python3 -m venv .bpy && .bpy/bin/pip install bpy==5.1.2
.bpy/bin/python blender_scripts/concept/render_shots.py moat out/moat.png             # final, 1600x900
.bpy/bin/python blender_scripts/concept/render_shots.py moat out/moat.png --quick --preview   # 640x360 layout check
.bpy/bin/python blender_scripts/concept/render_shots.py moat out/moat.png --blend      # also save a .blend to open
```

Or inside a Blender install: `blender -b -P blender_scripts/concept/render_shots.py -- moat out/moat.png`.

Shots: `causeway`, `moat`, `gallery`, `satra`, `guards`. On a 4-core CPU a final
frame takes roughly 5 to 15 minutes. A GPU is much faster: set `cycles.device = "GPU"`
in `scene.render_settings`.

## Layout (metres, +X = east, the temple faces west)

- Moat from x = -350 to -262, crossed by the outer causeway with naga heads at the west end
- Laterite enclosure wall at x = -250, with the long west gopura and three ruined towers
- Inner causeway from x = -240 to -80, with libraries at x = -160 and pools at x = -120
- Cruciform terrace at x = -76
- Third gallery, 116 x 100 m: pillared outer aisle, bas-relief inner wall, west cloister of four basins
- Second gallery at z = 9 m, then the Bakan up to z = 21 m: four corner towers and a central tower of about 68 m

## What is final and what is a blockout

The architecture, materials, lighting and atmosphere are meant to read as final art
direction. Takshaka and the guards are procedural blockouts, good enough for scale,
silhouette, costume and colour. Game-ready characters need a sculpt-and-retopo
pass (ZBrush or Blender sculpt, then rig) or an outsourced character artist.
