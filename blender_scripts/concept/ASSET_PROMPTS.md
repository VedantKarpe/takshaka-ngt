# External 3D asset prompts — Takshaka

Copy-paste prompts for AI 3D generators (Meshy, Tripo, Rodin and similar).
Generated assets come back into this folder and get refined in Blender.

## How to use these (read first)

**Characters and creatures: use two steps.**
Text-to-3D handles complex characters poorly. Image-to-3D from a clean front view does much better.

1. Paste the **Concept image** prompt into an image generator.
2. Pick the best result and check it:
   - full body is in frame
   - plain background
   - the pose is symmetrical
3. Feed that image to the tool's **Image-to-3D** mode.
   - Turn on A-pose / symmetry if the tool offers them.
   - Turn on quad remesh / PBR textures if the tool offers them.
4. If the tool only does text-to-3D, paste the **3D prompt** instead. It is kept under ~500 characters because several tools truncate longer prompts.

**Props and statues** work fine straight from text-to-3D.

**Temple architecture** (towers, galleries, causeway, moat) stays in our procedural Blender kit (`kit.py`/`scene.py`):
- it needs exact modular dimensions
- generators produce melted, non-tiling walls

Only the sculpted pieces below (statues, finials, lions) are worth generating.

### Hard rules (apply to every character)

- **Military guards only.** Every guard is a soldier.
- **Nothing that reads as priest, monk or Brahmin:**
  - no sacred thread across the chest
  - no forehead marks (tilak)
  - no prayer beads
  - no shaved head with a tuft
  - no flowing robes
  - **no saffron/orange cloth**, which reads as monk robes
- **Grounded realism.** Real anatomy, real materials, worn and used. No fantasy glow except Takshaka's eyes.
- **Era:** 12th-century Khmer (Angkor). This is an *inspiration* for silhouette and ornament, not a historical reconstruction.

### Export settings to ask for / use

| | Hero (Takshaka) | Guard | Creature | Prop | Statue |
|---|---|---|---|---|---|
| Triangle budget | 60–80k | 25–35k | 60k | 2–8k | 10–30k |
| Textures | 4K PBR | 2K PBR | 4K PBR | 1–2K PBR | 2K PBR |

- **Format:** GLB.
- **Scale:** real-world metres, origin at the feet/base, facing −Y (Blender front).
- **PBR maps:** base colour, normal, roughness, metallic, AO.
- **Base colour has no baked lighting or shadows.** This matters, because we relight everything at dusk.
- **Drop files in** `blender_scripts/concept/assets/` named like `guard_spearman_v1.glb`, `takshaka_v1.glb`. Add a `.png` of the source image with the same name, so we can iterate on the prompt.

---

## Shared blocks

**Style suffix**: append to every *concept image* prompt:
```
Grounded realism, AAA game character concept art, 12th-century Khmer Angkor era. Full body in frame, orthographic front view, symmetrical neutral A-pose, arms 40 degrees away from the body, feet shoulder-width apart, plain light grey background, flat even studio lighting, no cast shadows, sharp material detail, realistic skin pores, worn real materials.
```

**Negative prompt**: paste into every negative field (characters):
```
cartoon, stylized, anime, chibi, toy, plastic, low detail, blurry, cropped, multiple characters, background scenery, dramatic lighting, baked shadows, text, watermark, priest, monk, brahmin, sacred thread, tilak, forehead mark, prayer beads, shaved head, robes, saffron, orange cloth, religious symbols, halo, extra limbs, extra fingers, fused fingers, asymmetrical face
```

**Guard base**: all six guard prompts start with this:
```
Khmer temple guard soldier, athletic adult man, Southeast Asian features, warm brown skin, short black hair, black lacquered lamellar cuirass of small overlapping plates laced with dark red cord, bronze helmet with a plated neck guard, short wrapped cotton kilt tucked between the legs, wide leather belt, leather bracers, bare legs, simple leather sandals
```

---

## 1. Takshaka — the naga raja (hero)

A half-human serpent king: a man from the waist up, a serpent below, and a seven-headed cobra hood behind his head.
**Make two versions:**
- **A, the game mesh:** tail laid out straight behind. This is far easier to rig.
- **B, the hero / statue pose:** tail coiled.

**Concept image (A, game mesh)**
```
Takshaka, half-human serpent king. Upper body of a powerful muscular man, dark bronze-brown skin, stern regal face, amber eyes with slit pupils, long black hair. Tall tiered gold Khmer crown with a lotus-bud spire, broad gold collar, gold armlets and bracelets, short dark wrap with a gold plaque belt at the hips. From the hips down his body becomes a thick serpent tail of dark olive-black glossy scales with a pale banded belly, laid out straight on the ground behind him. Behind his head a fanned canopy of seven cobra heads on one shared hood, each with a small gold diadem and amber eyes. Arms held out from the body.
```
+ style suffix (swap "feet shoulder-width apart" for "standing upright on the tail") + negative prompt.

**3D prompt (text-to-3D fallback)**
```
Half-human serpent king, muscular man upper body with dark bronze skin, tiered gold Khmer crown, gold collar and armlets, gold belt; below the waist a long thick serpent tail with dark olive-black scales and pale belly, straight behind; seven cobra heads fanned as a hood behind his head. Realistic, PBR, A-pose arms, symmetrical.
```

**Version B (statue / hero pose):** use the same image prompt but replace the tail sentence with:
```
...his serpent tail coiled in a tight spiral beneath him, raising his upper body high, one hand open in command.
```

> **Tip:** if the generator fuses the seven heads into a blob, generate the **hood alone** with "fan of seven cobra heads sharing one spread hood, front view, gold diadems". We attach it in Blender. Our procedural hood in `naga_raja.py` can also stay as the fallback.

---

## 2. The great cobra (moat guardian / siege creature)

The giant serpent from the first renders. It guards the moat, or rears up and tries to break into the temple.

**Concept image**
```
Colossal king cobra rearing up out of dark water, hood fully spread, heavy armoured head with ridged brow plates, a weathered gold diadem fused into the scales of its crown, glowing amber eyes, mouth half open showing long fangs and a black mouth, dark olive-black scales with faint iridescent sheen and pale banded belly scales, battle scars and broken scales, water streaming off the body. Side three-quarter view, whole creature visible, plain grey background, even lighting, grounded realism, creature concept art.
```

**3D prompt**
```
Colossal realistic king cobra, rearing pose, hood fully spread, armoured head with ridged brow plates and a worn gold diadem, amber eyes, open mouth with long fangs, dark olive-black scales with pale banded belly, scars. PBR, high detail.
```

## 3. Naga balustrade terminal (stone statue)

A seven-headed stone serpent statue at the end of the causeway rails. It doubles as the "stone" version of Takshaka's kin.

**3D prompt (text-to-3D is fine)**
```
Weathered sandstone statue of a seven-headed cobra fanned into a single hood, rising from a low rounded body that runs back as a balustrade rail, Khmer Angkor style carving, grey-ochre sandstone with black lichen, moss in crevices, chipped edges, rain streaks. Realistic PBR, game-ready.
```

---

## 4. Guards (the six enemy roles)

For each guard: **guard base + role text + style suffix**, then the negative prompt.
The text-to-3D fallback is the guard base + role text, trimmed to ~500 characters.

| Role | Combat job |
|---|---|
| Spearman | Line infantry, reach and blocks |
| Archer | Ranged, harasses from galleries |
| Binder | Hurls a hook-chain that pins and drags Takshaka toward the fire. This replaces the old chant/pull mechanic. |
| Firekeeper | Feeds the great fire, throws oil, carries a torch |
| Drummer | Raises the alarm and buffs nearby guards |
| Captain | Boss / mini-boss |

**Spearman**
```
[guard base], dark indigo kilt, holding a tall spear with a long leaf-shaped bronze blade upright in the right hand, round rattan-and-hide shield with a bronze boss on the left forearm, disciplined steady expression.
```

**Archer**
```
[guard base] but with a quilted dark-green padded vest instead of the lamellar cuirass and an open-face bronze cap instead of the full helmet, dark green kilt, long bamboo longbow in the left hand, quiver of fletched arrows on the back, finger tab on the right hand, lean wiry build.
```

**Binder**
```
[guard base], very broad heavy build, thick leather gauntlets, a heavy iron grappling hook on a long iron chain coiled over his left shoulder and across his chest, leather apron over the cuirass, dark brown kilt, scarred forearms, grim expression.
```

**Firekeeper**
```
[guard base], soot-stained arms and face, scorched leather apron over the cuirass, burning wooden torch in the right hand, matte unglazed terracotta oil jar with rope handles in the left hand, dark red-brown kilt, singed edges on the cloth.
```

**Drummer**
```
[guard base] with a lighter half cuirass, deep red kilt, wooden barrel war drum with laced hide heads slung at the left hip on a leather strap, two short wooden drumsticks, young man, shouting mouth open.
```

**Captain (boss)**
```
[guard base], older veteran in his forties with a scar across the cheek, lamellar cuirass with gilded bronze edging and shoulder plates, helmet with a tall bronze crest shaped like a flame, deep indigo kilt with a gold-embroidered border, long straight double-edged sword with a long grip, large round bronze-faced shield, imposing build, commanding stare.
```

> **Variation:** once a role works, regenerate with "different face, different age" to get 2–3 face variants per role for crowds.

---

## 5. Props (text-to-3D directly)

Append to each: `realistic, worn, PBR, game-ready, single object, plain background`.

```
Khmer spear, 2.4 m wooden shaft wrapped in leather near the grip, long leaf-shaped bronze blade with a central ridge, bronze butt cap
```
```
Bamboo longbow, 1.8 m, lashed with dark cord at the grip, plain hemp string
```
```
Heavy iron grappling hook with three barbed prongs on a long chain of thick hand-forged iron links
```
```
Wooden torch with an oil-soaked cloth wrap at the head, charred and blackened
```
```
Matte unglazed terracotta oil jar, rounded body, narrow neck, two rope handles, oil stains down the side
```
```
Wooden barrel war drum with laced rawhide heads and a leather carry strap
```
```
Round shield of woven rattan covered in hide with a domed bronze centre boss, battle-scarred
```
```
Long straight double-edged bronze sword with a long wooden grip wrapped in cord and a small bronze guard
```
```
Large square fire pit of stacked laterite blocks, charred inside, heaped with burning logs and ash
```

## 6. Sculpted temple pieces (text-to-3D directly)

```
Khmer stone guardian lion statue, seated on its haunches, mouth open, stylised mane in carved curls, weathered grey sandstone with black lichen and moss, chipped, on a small square plinth
```
```
Khmer lotus-bud tower finial, stacked tiers of carved petals rising to a bud point, weathered sandstone, broken edges
```
```
Small weathered sandstone carved lintel block with a frieze of serpents and foliage scrolls, moss in the grooves
```

---

## Bringing assets back

1. Drop the GLB (and its source image) in `assets/`.
2. I'll import them into the concept scenes with the same dusk lighting as the procedural renders, so they can be judged in context.
3. Then I'll fix what generators usually get wrong:
   - retopology and clean UVs
   - de-lighting the albedo
   - fixing hands and teeth
   - separating props from hands
   - rigging (an auto-rig plus a spline rig for Takshaka's tail)

If a result is off, note what's wrong and I'll tune the prompt.
