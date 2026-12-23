"""Build the Showcase map /Game/Showcase/Maps/Showcase: "The Reading Hall", an old library under an oak barrel vault in late
morning sun. Media only: no map or seeded asset of the benchmark is opened or changed here.

Every one of the 1,002 items on the shelves (rows of old books, vases, clocks, cameras, bronzes) stands for one asset of the
bench corpus, with the asset's name on the brass-framed card in front of it: the 200 seeded defects and the 802 controls.
AGLShowcaseDirector replays the recorded reports over them (archive_items.json, made by make_archive_data.py): amber where
the stock validation run gave a warning; violet, red, cyan or green, by rule family, where GameplayLint gave a finding.

Runs inside the editor (UE 5.8.4 Python) through the queue, after ue_import_assets.py:
    Tools/showcase/ue_python.bat Tools/showcase/ue_build_scene.py
The map and every material are rebuilt from scratch on each run, so the scene is reproducible from this file, layout.py and
make_meshes.py. Material and placement helpers copied from UE5-SquadQuery's Showcase pipeline.

Units are centimetres. The hall runs along X from -1800 (door) to 1800 (great window); the shelves' front edges stand at
Y -470 and 470; the sun comes in from the south (-Y) and a little from the great window's side.
"""
import json
import math
import os
import random
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L  # noqa: E402  (next to this script)

ART = "/Game/Showcase/Art"
MAT = "/Game/Showcase/Materials"
MAP = "/Game/Showcase/Maps/Showcase"
MEL = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
assets = unreal.EditorAssetLibrary
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
PROJECT = os.path.normpath(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
NANITE = unreal.MaterialUsage.MATUSAGE_NANITE
INSTANCED = unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
FLOAT1, FLOAT2, FLOAT3, FLOAT4 = (getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{i}") for i in (1, 2, 3, 4))
REPORT = json.load(open(os.path.join(PROJECT, "Saved", "showcase_import_report.json"), encoding="utf-8"))
COUNTS = {}


def log(msg):
    unreal.log("SHOWCASE_SCENE " + msg)


def mesh(asset_id, name=None):
    """The imported mesh of a single object (or one part of it, by name). Models with glass come from their "_mask" copy."""
    for suffix in ("_2k", "_1k", "_2k_mask", ""):
        folder = f"{ART}/{asset_id}/{asset_id}{suffix}/StaticMeshes"
        path = f"{folder}/{name or asset_id + suffix}"
        if assets.does_asset_exist(path):
            return unreal.load_asset(path)
    raise RuntimeError(f"no mesh for {asset_id} {name or ''}")


def slots(static_mesh):
    return [str(m.material_slot_name) for m in static_mesh.get_editor_property("static_materials")]


def by_slot(static_mesh, mats, names):
    """{slot index: material} from {slot name: key into mats}; a slot without an entry is an error, not a grey surface."""
    out = {}
    for i, slot in enumerate(slots(static_mesh)):
        if slot not in names:
            raise RuntimeError(f"{static_mesh.get_name()}: no material for slot {slot}")
        out[i] = mats[names[slot]]
    return out


def tex(path):
    return unreal.load_asset(f"{ART}/{path}")


# --- Materials ------------------------------------------------------------------------------------------------------------------
def new_material(name):
    path = f"{MAT}/{name}"
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, MAT, unreal.Material, unreal.MaterialFactoryNew())


def expr(mat, cls, x, y, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def scalar(mat, name, value, x, y):
    return expr(mat, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=value)


def vector(mat, name, rgb, x, y):
    return expr(mat, unreal.MaterialExpressionVectorParameter, x, y, parameter_name=name,
                default_value=unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))


def custom_input(name):
    """A Custom node input (the struct has no keyword constructor in Python, so its field is set by name)."""
    ci = unreal.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def link(a, b, b_input, a_output=""):
    if not MEL.connect_material_expressions(a, a_output, b, b_input):
        raise RuntimeError(f"connect failed: {a.get_name()}.{a_output} -> {b.get_name()}.{b_input}")


def to_prop(a, prop, a_output=""):
    if not MEL.connect_material_property(a, a_output, prop):
        raise RuntimeError(f"property connect failed: {a.get_name()} -> {prop}")


def world_uv(mat, plane, tile_cm, x, y):
    """World position projected on one plane ("xy", "xz" or "yz") / tile size: UVs that don't depend on a mesh's own UVs,
    so a stretched cube shows its texture at true scale (no stretching)."""
    wp = expr(mat, unreal.MaterialExpressionWorldPosition, x, y)
    mask = {"xy": dict(r=True, g=True, b=False), "xz": dict(r=True, g=False, b=True), "yz": dict(r=False, g=True, b=True)}[plane]
    m = expr(mat, unreal.MaterialExpressionComponentMask, x + 150, y, a=False, **mask)
    link(wp, m, "")
    div = expr(mat, unreal.MaterialExpressionDivide, x + 300, y, const_b=tile_cm)
    link(m, div, "A")
    return div


def texture_sample(mat, texture, uv, x, y, normal=False):
    t = expr(mat, unreal.MaterialExpressionTextureSample, x, y, texture=texture)
    if normal:
        t.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    elif texture.get_editor_property("compression_settings") == unreal.TextureCompressionSettings.TC_MASKS:
        t.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    elif not texture.get_editor_property("srgb"):
        t.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    link(uv, t, "UVs")
    return t


def finish(mat, usages=()):
    MEL.layout_material_expressions(mat)
    for usage in usages:
        MEL.set_base_material_usage(mat, usage, True)
    MEL.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def texture_set(asset_id, res="2k"):
    """The colour, normal and roughness maps of a Poly Haven texture set . Roughness comes from its own map, or from
    the green channel of the packed AO/roughness/metal map when only that one exists. The colour map is "diff", "col" or
    "albedo"."""
    base = f"{asset_id}/{asset_id}"

    def first(*suffixes):
        return next(tex(f"{base}_{s}_{res}") for s in suffixes if assets.does_asset_exist(f"{ART}/{base}_{s}_{res}"))

    rough = (first("rough"), "R") if assets.does_asset_exist(f"{ART}/{base}_rough_{res}") else (first("arm"), "G")
    return first("diff", "col", "albedo"), first("nor_gl"), rough


def custom(m, code, inputs, output=FLOAT3, x=-600, y=0):
    """A Custom node with its inputs connected: {name: expression} or {name: (expression, output pin)}."""
    node = expr(m, unreal.MaterialExpressionCustom, x, y, output_type=output, code=code, inputs=[custom_input(k) for k in inputs])
    for k, source in inputs.items():
        source, pin = source if isinstance(source, tuple) else (source, "")
        link(source, node, k, pin)
    return node


def parameter(m, name, x=-1500, y=900):
    """One number of the director's parameter collection."""
    return expr(m, unreal.MaterialExpressionCollectionParameter, x, y, collection=COLLECTION, parameter_name=name)


def instance_value(m, index, y=0):
    return expr(m, unreal.MaterialExpressionPerInstanceCustomData, -1500, y, data_index=index, const_default_value=-1.0)


def masked(m, source, x=-300, y=0, **channels):
    node = expr(m, unreal.MaterialExpressionComponentMask, x, y, **{**dict(r=False, g=False, b=False, a=False), **channels})
    link(source, node, "")
    return node


# The scan's light line on the room itself: a thin bright line where the front is, and a soft glow around it.
SWEEP = """
float d = abs(Pos.x - SweepX);
float line_ = exp(-d * d / 6.0) * 2.6 + exp(-d / 22.0) * 0.16;
return lerp(float3(1.0, 0.55, 0.12), float3(0.25, 1.0, 0.80), SweepLint) * line_ * SweepStrength;
"""


def sweep(m):
    return custom(m, SWEEP, {"Pos": expr(m, unreal.MaterialExpressionWorldPosition, -1500, 700), **{k: parameter(m, k) for k in ("SweepX", "SweepLint", "SweepStrength")}},
                  FLOAT3, -700, 800)


def make_uv_surface(name, asset_id, tint, rough_range, res="2k", tile=1.0, metallic=0.0, world=0.0, lum=0.0, normal=1.0):
    """A texture set on the generated meshes' own UVs (`world` > 0: on the floor's world position instead, that many
    centimetres per repeat). `lum` > 0 turns the photo into brightness only, around that average, before the tint."""
    m = new_material(name)
    diff, nor, (rough, channel) = texture_set(asset_id, res)
    if world:
        uv = world_uv(m, "xy", world, -1900, 0)
    else:
        uv = expr(m, unreal.MaterialExpressionTextureCoordinate, -1900, 0, u_tiling=tile, v_tiling=tile)
    # Large, soft differences in tone: a hall is never one even colour.
    color = custom(m, "float3 c = Lum > 0.0 ? (dot(C, float3(0.3, 0.59, 0.11)) / Lum).xxx : C;\n"
                      "float n = sin(Pos.x * 0.0071 + Pos.z * 0.013) * sin(Pos.y * 0.0093 - Pos.x * 0.0031 + 1.7) * 0.5 + 0.5;\n"
                      "return saturate(c * T * lerp(0.88, 1.08, n));",
                   {"C": (texture_sample(m, diff, uv, -1300, -300), "RGB"), "T": vector(m, "Tint", tint, -1300, -600),
                    "Lum": scalar(m, "PhotoAverage", lum, -1300, -450), "Pos": expr(m, unreal.MaterialExpressionWorldPosition, -1300, -750)}, FLOAT3, -700, -300)
    to_prop(color, MP.MP_BASE_COLOR)
    rough_mix = expr(m, unreal.MaterialExpressionLinearInterpolate, -600, 300, const_a=rough_range[0], const_b=rough_range[1])
    link(texture_sample(m, rough, uv, -1300, 300), rough_mix, "Alpha", channel)
    to_prop(rough_mix, MP.MP_ROUGHNESS)
    if metallic:
        to_prop(scalar(m, "Metallic", metallic, -600, 450), MP.MP_METALLIC)
    bump = custom(m, "return normalize(float3(N.xy * S, N.z));", {"N": (texture_sample(m, nor, uv, -1300, 0, normal=True), "RGB"), "S": scalar(m, "Bump", normal, -1300, 150)}, FLOAT3, -700, 0)
    to_prop(bump, MP.MP_NORMAL)
    to_prop(sweep(m), MP.MP_EMISSIVE_COLOR)
    return finish(m, (NANITE,))


def make_paint(name, rgb, roughness, metallic=0.0):
    """A plain paint or metal that also takes the scan's light line."""
    m = new_material(name)
    to_prop(vector(m, "Color", rgb, -500, -200), MP.MP_BASE_COLOR)
    to_prop(scalar(m, "Roughness", roughness, -500, 0), MP.MP_ROUGHNESS)
    to_prop(scalar(m, "Metallic", metallic, -500, 150), MP.MP_METALLIC)
    to_prop(sweep(m), MP.MP_EMISSIVE_COLOR)
    return finish(m, (NANITE,))


# Which light an instance shows (returns colour * strength, and how lit it is). Per-instance custom data, written once by
# AGLShowcaseDirector::BuildShelves: 0 X, 1 distance to the ledger, 2 stock, 3 rule, 4 rule of the new finding.
GLOW = """
const float3 Rules[6] = { %s };
float stock = Stock * smoothstep(0.0, 45.0, StockFront - X) * (1.0 - smoothstep(-30.0, 15.0, LintFront - X));
float lint = step(-0.5, Rule) * smoothstep(0.0, 45.0, LintFront - X);
float victim = step(-0.5, Victim) * smoothstep(0.0, 70.0, VictimRadius - Dist);
float3 color = victim > 0.0 ? Rules[(int)clamp(Victim + 0.5, 0.0, 5.0)] : (lint > 0.0 ? Rules[(int)clamp(Rule + 0.5, 0.0, 5.0)] : float3(%s));
float lit = max(victim, max(lint, stock));
float behind = victim > 0.0 ? VictimRadius - Dist : (lint > 0.0 ? LintFront - X : StockFront - X);
return float4(color * (1.0 + 0.9 * exp(-max(behind, 0.0) / 120.0)), lit);
""" % (", ".join("float3(%g, %g, %g)" % c for c in L.RULE_COLORS), "%g, %g, %g" % L.STOCK_COLOR)


def glow(m):
    names = ("X", "Dist", "Stock", "Rule", "Victim")
    return custom(m, GLOW, {**{k: instance_value(m, i, 1100 + 120 * i) for i, k in enumerate(names)},
                            **{k: parameter(m, k, -1500, 1800) for k in ("StockFront", "LintFront", "VictimRadius")}}, FLOAT4, -900, 1200)


ITEM_COLOR = "return lerp(C, lerp(C, G.rgb * (dot(C, float3(0.3, 0.59, 0.11)) * 0.9 + 0.05), 0.7), G.a);"
# A lit item glows from its edges inwards, and its own surface still shows through.
ITEM_GLOW = "return G.rgb * G.a * Strength * (0.10 + 0.9 * pow(1.0 - saturate(dot(N, V)), 2.0) + 2.2 * dot(C, float3(0.3, 0.59, 0.11))) + Sweep * 0.8;"


def finish_item(m, color, normal_ws=None):
    """The part every shelf material shares: the item's own colour, tinted and glowing when the reports say so."""
    g = glow(m)
    to_prop(custom(m, ITEM_COLOR, {"C": color, "G": g}, FLOAT3, -400, -300), MP.MP_BASE_COLOR)
    to_prop(custom(m, ITEM_GLOW, {"G": g, "C": color, "N": expr(m, unreal.MaterialExpressionPixelNormalWS, -900, 600), "V": expr(m, unreal.MaterialExpressionCameraVectorWS, -900, 700),
                                  "Strength": scalar(m, "GlowStrength", ITEM_STRENGTH, -900, 800), "Sweep": sweep(m)}, FLOAT3, -400, 700), MP.MP_EMISSIVE_COLOR)


def make_model_parent():
    """The scanned objects: their own colour, normal and packed roughness/metal maps, as parameters."""
    m = new_material("M_SC_Object")
    uv = expr(m, unreal.MaterialExpressionTextureCoordinate, -1900, 0)

    def sample(name, default, kind, y):
        t = expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -1500, y, parameter_name=name, texture=unreal.load_asset(default))
        t.set_editor_property("sampler_type", kind)
        link(uv, t, "UVs")
        return t

    diff = sample("Diffuse", "/Engine/EngineMaterials/DefaultDiffuse", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -300)
    nor = sample("Normal", "/Engine/EngineMaterials/DefaultNormal", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, 0)
    arm = sample("RoughMetal", BLACK_LINEAR, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, 300)
    color = custom(m, "return C * T;", {"C": (diff, "RGB"), "T": vector(m, "Tint", (1.0, 1.0, 1.0), -1500, -500)}, FLOAT3, -1000, -300)
    finish_item(m, color)
    to_prop(nor, MP.MP_NORMAL, "RGB")
    to_prop(arm, MP.MP_ROUGHNESS, "G")
    to_prop(arm, MP.MP_METALLIC, "B")
    return finish(m, (NANITE, INSTANCED))


def make_hidden():
    """The panes of clocks and lamps: Nanite can't draw glass, so they are cut away."""
    m = new_material("M_SC_NoGlass")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    to_prop(scalar(m, "Mask", 0.0, -300, 0), MP.MP_OPACITY_MASK)
    return finish(m, (NANITE, INSTANCED))


def model_materials(static_mesh, parent, hidden):
    """One instance of `parent` per slot, with the textures the importer gave that slot's own material."""
    out = []
    for i, slot in enumerate(static_mesh.get_editor_property("static_materials")):
        slot_name = str(slot.material_slot_name)
        if any(k in slot_name.lower() for k in ("glass", "lense", "flame", "_film")):
            out.append(hidden)
            continue
        source = slot.material_interface
        found = {}
        for param in MEL.get_texture_parameter_names(source):
            texture = MEL.get_material_instance_texture_parameter_value(source, param)
            low = str(param).lower()
            for key, target in (("basecolor", "Diffuse"), ("diffuse", "Diffuse"), ("normal", "Normal"), ("metallicroughness", "RoughMetal")):
                if texture and key in low and "/Engine/" not in texture.get_path_name() and target not in found:
                    found[target] = texture
        if "Diffuse" not in found:
            raise RuntimeError(f"{static_mesh.get_name()} {slot_name}: no colour map among {[str(p) for p in MEL.get_texture_parameter_names(source)]}")
        name = f"MI_SC_{static_mesh.get_name()}_{i}"
        if assets.does_asset_exist(f"{MAT}/{name}"):
            assets.delete_asset(f"{MAT}/{name}")
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, parent)
        for target, texture in found.items():
            MEL.set_material_instance_texture_parameter_value(mi, target, texture)
        assets.save_loaded_asset(mi)
        out.append(mi)
    return out


LEATHERS = """
const float3 Dyes[9] = { float3(0.20, 0.022, 0.020), float3(0.030, 0.080, 0.045), float3(0.020, 0.040, 0.105), float3(0.30, 0.145, 0.055), float3(0.105, 0.045, 0.022),
                         float3(0.020, 0.018, 0.018), float3(0.36, 0.20, 0.060), float3(0.46, 0.36, 0.215), float3(0.13, 0.020, 0.045) };
"""


def make_book(kind):
    """The four surfaces of the old books: leather (dyed per book: vertex colour, and per row: the instance's random number),
    paper, gilt and the spine labels."""
    m = new_material(f"M_SC_Book{kind.capitalize()}")
    book = expr(m, unreal.MaterialExpressionVertexColor, -1500, -600)
    rnd = instance_value(m, 7, -450)
    if kind in ("cover", "label"):
        diff, nor, (rough, channel) = texture_set("brown_leather")
        uv = expr(m, unreal.MaterialExpressionTextureCoordinate, -1900, 0, u_tiling=1.3, v_tiling=1.3)
        photo = texture_sample(m, diff, uv, -1500, -300)
        pick = ("int k = (int)floor(frac(V.r * 7.31 + R * 3.77) * 8.999); float3 dye = Dyes[k];" if kind == "cover" else
                "float3 dye = frac(V.r * 5.1 + R * 9.7) > 0.5 ? float3(0.16, 0.012, 0.012) : float3(0.016, 0.014, 0.014);")
        color = custom(m, LEATHERS + pick + "\nfloat l = dot(C, float3(0.3, 0.59, 0.11)) / 0.075;\nreturn saturate(dye * lerp(1.0, l, 0.8) * lerp(0.7, 1.25, V.g));",
                       {"V": (book, ""), "R": rnd, "C": (photo, "RGB")}, FLOAT3, -1000, -400)
        mix = expr(m, unreal.MaterialExpressionLinearInterpolate, -600, 300, const_a=0.38, const_b=0.72)
        link(texture_sample(m, rough, uv, -1500, 300), mix, "Alpha", channel)
        to_prop(mix, MP.MP_ROUGHNESS)
        to_prop(texture_sample(m, nor, uv, -1500, 0, normal=True), MP.MP_NORMAL, "RGB")
    elif kind == "paper":
        pos = expr(m, unreal.MaterialExpressionTextureCoordinate, -1900, 0)
        color = custom(m, "float pages = frac(sin(floor(UV.x * 900.0) * 12.9898) * 43758.5453);\nreturn lerp(float3(0.42, 0.33, 0.20), float3(0.62, 0.53, 0.37), pages) * lerp(0.8, 1.05, V.g);",
                       {"UV": pos, "V": (book, "")}, FLOAT3, -1000, -400)
        to_prop(scalar(m, "Roughness", 0.9, -600, 300), MP.MP_ROUGHNESS)
    else:
        color = custom(m, "return float3(0.78, 0.52, 0.20) * lerp(0.75, 1.05, V.b);", {"V": (book, "")}, FLOAT3, -1000, -400)
        to_prop(scalar(m, "Roughness", 0.34, -600, 300), MP.MP_ROUGHNESS)
        to_prop(scalar(m, "Metallic", 1.0, -600, 450), MP.MP_METALLIC)
    finish_item(m, color)
    return finish(m, (NANITE, INSTANCED))


def make_card():
    """The card in front of an item: its asset's name in black ink on ivory; when the item lights up, the card takes the
    rule's colour and shows the finding instead."""
    m = new_material("M_SC_Card")
    uv = expr(m, unreal.MaterialExpressionTextureCoordinate, -2300, 0)
    g = glow(m)

    def cell(index, cols, rows, y):
        return custom(m, "float2 c = float2(fmod(I + 0.5, Cols), floor((I + 0.5) / Cols)); return (floor(c) + clamp(UV, 0.01, 0.99)) / float2(Cols, Rows);",
                      {"UV": uv, "I": instance_value(m, index, y), "Cols": scalar(m, f"Cols{index}", cols, -2300, y), "Rows": scalar(m, f"Rows{index}", rows, -2300, y + 80)}, FLOAT2, -1900, y)

    name = texture_sample(m, tex("printed/T_CardNames"), cell(5, L.CARD_TOP_COLS, L.CARD_TOP_ROWS, 200), -1500, 200)
    own = custom(m, "return (Victim > -0.5 && VictimRadius > 1.0) ? Findings + Victim : (Rule > -0.5 ? Own : Findings + 6.0);",
                 {"Victim": instance_value(m, 4, 600), "VictimRadius": parameter(m, "VictimRadius"), "Rule": instance_value(m, 3, 700), "Own": instance_value(m, 6, 800),
                  "Findings": scalar(m, "FindingCount", float(FINDINGS), -2300, 900)}, FLOAT1, -2100, 600)
    stock = custom(m, "return (LintFront - X > 0.0 || VictimRadius > 1.0) ? Own : Findings + 6.0;",
                   {"LintFront": parameter(m, "LintFront"), "X": instance_value(m, 0, 1000), "VictimRadius": parameter(m, "VictimRadius"), "Own": own,
                    "Findings": scalar(m, "FindingCount2", float(FINDINGS), -2300, 1000)}, FLOAT1, -2000, 700)
    find_uv = custom(m, "float2 c = float2(fmod(I + 0.5, Cols), floor((I + 0.5) / Cols)); return (floor(c) + clamp(UV, 0.01, 0.99)) / float2(Cols, Rows);",
                     {"UV": uv, "I": stock, "Cols": scalar(m, "ColsF", L.CARD_RULE_COLS, -2300, 500), "Rows": scalar(m, "RowsF", L.CARD_RULE_ROWS, -2300, 580)}, FLOAT2, -1800, 600)
    finding = texture_sample(m, tex("printed/T_CardFindings"), find_uv, -1500, 600)
    to_prop(custom(m, "float3 paper = float3(0.70, 0.62, 0.46) * lerp(0.08, 1.0, A); return lerp(paper, G.rgb * 0.3 * B, G.a);",
                   {"A": (name, "R"), "B": (finding, "R"), "G": g}, FLOAT3, -700, 0), MP.MP_BASE_COLOR)
    to_prop(custom(m, "return lerp(G.rgb, float3(1, 1, 1), 0.10) * G.a * lerp(0.02, 1.0, B) * Strength;", {"B": (finding, "R"), "G": g, "Strength": scalar(m, "GlowStrength", CARD_STRENGTH, -900, 400)},
                   FLOAT3, -700, 300), MP.MP_EMISSIVE_COLOR)
    to_prop(scalar(m, "Roughness", 0.75, -500, 150), MP.MP_ROUGHNESS)
    return finish(m, (NANITE, INSTANCED))


def make_plain(name, rgb, roughness):
    """One colour, without the scan's light line."""
    m = new_material(name)
    to_prop(vector(m, "Color", rgb, -500, -200), MP.MP_BASE_COLOR)
    to_prop(scalar(m, "Roughness", roughness, -500, 0), MP.MP_ROUGHNESS)
    return finish(m, (NANITE,))


def make_shade(name, rgb, glow_rgb, strength, two_sided=False):
    """The lamps' glass, lit from inside: brighter where one looks straight at it, darker towards the edge."""
    m = new_material(name)
    m.set_editor_property("two_sided", two_sided)
    to_prop(vector(m, "Glass", rgb, -900, -200), MP.MP_BASE_COLOR)
    to_prop(scalar(m, "Roughness", 0.12, -900, 0), MP.MP_ROUGHNESS)
    to_prop(custom(m, "return Glow * Strength * lerp(0.35, 1.0, saturate(dot(N, V)));",
                   {"Glow": vector(m, "GlowColor", glow_rgb, -900, 150), "Strength": scalar(m, "GlowStrength", strength, -900, 300), "N": expr(m, unreal.MaterialExpressionPixelNormalWS, -900, 400),
                    "V": expr(m, unreal.MaterialExpressionCameraVectorWS, -900, 500)}, FLOAT3, -500, 200), MP.MP_EMISSIVE_COLOR)
    return finish(m, (NANITE,))


def make_carpet():
    """The runner: deep green wool with two gold lines and a small lozenge pattern, drawn from its own UVs in centimetres."""
    m = new_material("M_SC_Carpet")
    pos = expr(m, unreal.MaterialExpressionWorldPosition, -1200, 0)
    color = custom(m, "float edge = 105.0 - abs(Pos.y); float2 q = Pos.xy / 21.0; float2 f = abs(frac(q) - 0.5); float loz = step(f.x + f.y, 0.16) + step(abs(f.x + f.y - 0.36), 0.025);\n"
                      "float wool = frac(sin(dot(floor(Pos.xy / 0.35), float2(12.9898, 78.233))) * 43758.5453);\n"
                      "float3 green = float3(0.030, 0.105, 0.062), dark = float3(0.014, 0.045, 0.030), gold = float3(0.46, 0.28, 0.08), wine = float3(0.20, 0.020, 0.022);\n"
                      "float3 c = edge < 26.0 ? wine : lerp(green, lerp(gold, green, 0.55), saturate(loz) * 0.6);\n"
                      "if (abs(edge - 27.0) < 1.6 || abs(edge - 5.0) < 1.4) c = gold;\n"
                      "if (edge > 26.0 && abs(edge - 33.0) < 0.8) c = dark;\n"
                      "return c * lerp(0.55, 1.35, wool);", {"Pos": pos}, FLOAT3, -700, -200)
    to_prop(color, MP.MP_BASE_COLOR)
    to_prop(scalar(m, "Roughness", 0.96, -500, 100), MP.MP_ROUGHNESS)
    to_prop(scalar(m, "Specular", 0.15, -500, 200), MP.MP_SPECULAR)
    to_prop(sweep(m), MP.MP_EMISSIVE_COLOR)
    return finish(m, (NANITE,))


def make_page():
    m = new_material("M_SC_LedgerPage")
    uv = expr(m, unreal.MaterialExpressionTextureCoordinate, -900, 0)
    page = texture_sample(m, tex("printed/T_LedgerPages"), uv, -600, 0)
    to_prop(custom(m, "return C * float3(0.92, 0.88, 0.80);", {"C": (page, "RGB")}, FLOAT3, -300, 0), MP.MP_BASE_COLOR)
    # In the incremental view the ledger is where the change was made: its page glows a little.
    to_prop(custom(m, "return C * C * saturate(R / 200.0) * 0.45;", {"C": (page, "RGB"), "R": parameter(m, "VictimRadius")}, FLOAT3, -300, 200), MP.MP_EMISSIVE_COLOR)
    to_prop(scalar(m, "Roughness", 0.85, -300, 400), MP.MP_ROUGHNESS)
    return finish(m, (NANITE,))


def make_sheet():
    """The scan itself: a thin sheet of light across the hall, brightest at its edge and with a fine drifting grain."""
    m = new_material("M_SC_Sheet")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    pos = expr(m, unreal.MaterialExpressionWorldPosition, -900, 0)
    to_prop(custom(m, f"float top = Pos.z < {L.SPRING:g} ? 1e4 : {L.SPRING:g} + {L.RISE:g} * sqrt(saturate(1.0 - Pos.y * Pos.y / {L.WALL ** 2:g}));\n"
                      "float inside = step(Pos.z, top);\n"
                      "float lines = pow(0.5 + 0.5 * sin(Pos.z * 0.42), 24.0) * 0.5 + pow(0.5 + 0.5 * sin(Pos.y * 0.42), 24.0) * 0.5;\n"
                      "float fade = lerp(0.35, 1.0, saturate(abs(Pos.y) / 480.0)) * saturate(1.15 - Pos.z / 900.0);\n"
                      "return lerp(float3(1.0, 0.55, 0.12), float3(0.20, 1.0, 0.78), SweepLint) * (0.020 + 0.055 * lines) * fade * inside * SweepStrength;",
                   {"Pos": pos, "SweepLint": parameter(m, "SweepLint"), "SweepStrength": parameter(m, "SweepStrength")}, FLOAT3, -500, 0), MP.MP_EMISSIVE_COLOR)
    return finish(m)


def make_dust():
    """Specks of dust, lit by the sun only: they show inside the shafts and disappear in the shade."""
    m = new_material("M_SC_Dust")
    m.set_editor_property("two_sided", True)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    to_prop(vector(m, "Color", (1.0, 0.93, 0.80), -500, -200), MP.MP_BASE_COLOR)
    to_prop(vector(m, "Through", (1.0, 0.90, 0.75), -500, 0), MP.MP_SUBSURFACE_COLOR)
    to_prop(scalar(m, "Roughness", 0.8, -500, 100), MP.MP_ROUGHNESS)
    drift = custom(m, "float t = T * 0.11; return float3(sin(t * (1.0 + R) + R * 40.0) * 26.0, cos(t * (1.3 - R * 0.5) + R * 90.0) * 22.0, sin(t * 0.8 + R * 60.0) * 24.0 - 8.0 * sin(t * 0.35 + R * 17.0));",
                   {"T": expr(m, unreal.MaterialExpressionTime, -900, 300), "R": instance_value(m, 0, 400)}, FLOAT3, -500, 300)
    to_prop(drift, MP.MP_WORLD_POSITION_OFFSET)
    return finish(m, (INSTANCED,))


def make_collection():
    """The five numbers a scan is made of, shared by every material (AGLShowcaseDirector::WriteParameters)."""
    path = f"{MAT}/MPC_Showcase"
    if assets.does_asset_exist(path):          # kept, not made again: the materials of the last build still refer to it
        return unreal.load_asset(path)
    c = unreal.AssetToolsHelpers.get_asset_tools().create_asset("MPC_Showcase", MAT, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    rows = []
    for name, value in (("StockFront", -100000.0), ("LintFront", -100000.0), ("VictimRadius", 0.0), ("SweepX", -100000.0), ("SweepStrength", 0.0), ("SweepLint", 0.0)):
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", value)
        rows.append(p)
    c.set_editor_property("scalar_parameters", rows)
    assets.save_loaded_asset(c)
    return c


def make_glow(name, color, strength):
    """Opaque glowing surface (a lamp's diffuser): opaque, so it shows in reflections and Lumen's screen traces."""
    m = new_material(name)
    to_prop(vector(m, "Base", (0.9, 0.9, 0.9), -500, -200), unreal.MaterialProperty.MP_BASE_COLOR)
    glow = vector(m, "GlowColor", color, -700, 100)
    gain = scalar(m, "GlowStrength", strength, -700, 250)
    mul = expr(m, unreal.MaterialExpressionMultiply, -400, 150)
    link(glow, mul, "A")
    link(gain, mul, "B")
    to_prop(mul, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return finish(m, (NANITE,))


def make_sky():
    """Unlit sky dome: the HDRI cube map seen along the view direction, rotated by Yaw."""
    m = new_material("M_SC_Sky")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("is_sky", True)
    cam = expr(m, unreal.MaterialExpressionCameraVectorWS, -900, 0)
    yaw = scalar(m, "YawDegrees", SKY_YAW, -900, 150)
    rot = expr(m, unreal.MaterialExpressionCustom, -600, 0, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
               code="float s = sin(radians(Yaw)); float c = cos(radians(Yaw)); float3 d = -Dir;\n"
                    "return float3(c * d.x - s * d.y, s * d.x + c * d.y, d.z);",
               inputs=[custom_input("Dir"), custom_input("Yaw")])
    link(cam, rot, "Dir")
    link(yaw, rot, "Yaw")
    cube = expr(m, unreal.MaterialExpressionTextureSampleParameterCube, -300, 0, parameter_name="Sky", texture=tex(HDRI))
    link(rot, cube, "UVs")
    gain = scalar(m, "Intensity", SKY_INTENSITY, -300, 250)
    mul = expr(m, unreal.MaterialExpressionMultiply, 0, 0)
    # The photographed sun disc is thousands of times brighter than the sky; the DirectionalLight already gives that light,
    # so the disc is capped, else the SkyLight would add a second, shadowless sun.
    cap = expr(m, unreal.MaterialExpressionCustom, -150, 0, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, code="return min(C, 6.0);",
               inputs=[custom_input("C")])
    link(cube, cap, "C", "RGB")
    link(cap, mul, "A")
    link(gain, mul, "B")
    to_prop(mul, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return finish(m)


# --- Actors ---------------------------------------------------------------------------------------------------------------------
def spawn(cls, loc, rot=(0.0, 0.0, 0.0), label=None, folder=None):
    a = actors.spawn_actor_from_class(cls, unreal.Vector(*loc), unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]))
    if label:
        a.set_actor_label(label)
    if folder:
        a.set_folder_path(folder)
    return a


def place(static_mesh, loc, yaw=0.0, scale=1.0, label=None, folder="Dressing", materials=None, shadows=True, pitch=0.0, roll=0.0):
    a = spawn(unreal.StaticMeshActor, loc, (roll, pitch, yaw), label, folder)
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.STATIC)
    c.set_static_mesh(static_mesh)
    c.set_world_scale3d(unreal.Vector(scale, scale, scale) if not isinstance(scale, tuple) else unreal.Vector(*scale))
    c.set_collision_profile_name("NoCollision")
    c.set_editor_property("cast_shadow", shadows)
    for i, mat in (materials or {}).items():
        c.set_material(i, mat)
    COUNTS[folder] = COUNTS.get(folder, 0) + 1
    return a


def rotate(v, roll, pitch, yaw):
    """A vector turned by an Unreal rotator (degrees): the rows of FRotationMatrix (RotationTranslationMatrix.h:72-85), as a row vector."""
    sp, cp = math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
    sy, cy = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    sr, cr = math.sin(math.radians(roll)), math.cos(math.radians(roll))
    rows = ((cp * cy, cp * sy, sp), (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp),
            (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp))
    return tuple(v[0] * rows[0][i] + v[1] * rows[1][i] + v[2] * rows[2][i] for i in range(3))


def bounds(static_mesh):
    r = REPORT[static_mesh.get_path_name()]
    return r["min"], r["max"]


def seat(static_mesh, x, y, z, yaw, scale):
    """Location that puts the mesh's footprint centre at (x, y) and its lowest point at z."""
    lo, hi = bounds(static_mesh)
    centre = rotate(((lo[0] + hi[0]) / 2 * scale, (lo[1] + hi[1]) / 2 * scale, 0.0), 0.0, 0.0, yaw)
    return x - centre[0], y - centre[1], z - lo[2] * scale


def put(asset_id, x, y, z, yaw=0.0, scale=1.0, name=None, folder="Dressing", materials=None, shadows=True):
    m = mesh(asset_id, name)
    return place(m, seat(m, x, y, z, yaw, scale), yaw, scale, folder=folder, materials=materials, shadows=shadows)


def box(x0, x1, y0, y1, z0, z1, material, folder="Building"):
    return place(unreal.load_asset("/Engine/BasicShapes/Cube"), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                 scale=((x1 - x0) / 100.0, (y1 - y0) / 100.0, (z1 - z0) / 100.0), folder=folder, materials={0: material})


# --- The hall -------------------------------------------------------------------------------------------------------------------
HALL_SLOTS = {"wood": "oak", "wood_dark": "oak_dark", "brass": "brass", "shell": "shell", "plaster": "plaster", "white": "white", "frame": "frame",
              "vault_plaster": "vault", "leather": "table_leather", "shade": "shade", "shade_inside": "shade_inside", "bulb": "bulb", "carpet": "carpet",
              "page": "page", "paper": "page_edge", "card": "card"}


def own(name, mats):
    m = mesh(name)
    return m, by_slot(m, mats, HALL_SLOTS)


def hall(mats):
    for name, y in (("shelf_bay", L.FRONT), ("window_bay", L.WALL)):
        m, materials = own(name, mats)
        for b in range(L.BAYS):
            x = -L.HX + L.BAY * (b + 0.5)
            place(m, (x, y, 0.0), 0.0, folder="Building", materials=materials)
            place(m, (x, -y, 0.0), 180.0, folder="Building", materials=materials)
    m, materials = own("vault", mats)
    for b in range(L.BAYS):
        place(m, (-L.HX + L.BAY * (b + 0.5), 0.0, 0.0), 0.0, folder="Building", materials=materials)
    m, materials = own("wall_east", mats)
    place(m, (L.HX, 0.0, 0.0), -90.0, folder="Building", materials=materials)
    m, materials = own("wall_west", mats)
    place(m, (-L.HX, 0.0, 0.0), 90.0, folder="Building", materials=materials)
    box(-L.HX - 80, L.HX + 80, -600, 600, -20, 0, mats["parquet"], "Building")
    for side in (-1, 1):                 # outside, over the joint of wall and vault: without it the sun drew a dotted line on the west wall
        y0, y1 = sorted((side * (L.WALL + 10.0), side * (L.WALL + 90.0)))
        box(-L.HX - 80, L.HX + 80, y0, y1, L.SPRING - 12.0, L.SPRING + 60.0, mats["shell"], "Building")
    m, materials = own("runner", mats)
    place(m, (0, 0, 0), 0.0, folder="Building", materials=materials)


def lamp(x, y, z, yaw, mats, strength=1.0):
    m, materials = own("lamp", mats)
    place(m, (x, y, z), yaw, folder="Lamps", materials=materials)
    light = spawn(unreal.PointLight, (x, y, z + 27.0), label="LampLight", folder="Lamps")
    c = light.light_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    c.set_editor_property("intensity", LAMP_CANDELA * strength)
    c.set_editor_property("use_temperature", True)
    c.set_editor_property("temperature", 2900.0)
    c.set_editor_property("attenuation_radius", 260.0)
    c.set_editor_property("source_radius", 1.6)
    c.set_editor_property("cast_shadows", True)
    c.set_editor_property("volumetric_scattering_intensity", 0.2)


def furnish(mats):
    rnd = random.Random(5)
    top = 78.0
    table, table_materials = own("table", mats)
    for i, x in enumerate(TABLES):
        place(table, (x, 0.0, 1.1), 0.0, folder="Furniture", materials=table_materials)
        for side in (-1, 1):
            lamp(x + side * 82.0, 0.0, top + 1.2, 0.0, mats)
            for dx in (-72.0, 74.0):
                if rnd.random() < 0.85:
                    # The chair's front is +Y: it looks at the table, a little pulled out and turned.
                    put("GreenChair_01", x + dx + rnd.uniform(-9, 9), side * (99.0 + rnd.uniform(0, 26)), 0.6, (0.0 if side < 0 else 180.0) + rnd.uniform(-16, 16), 1.0, folder="Furniture")
        for side, dx in ((-1, -30.0), (1, 38.0)):                 # an open book or two and what the last reader left
            m, materials = own("ledger", mats)
            if (i + side) % 3 != 0:
                place(m, (x + dx + rnd.uniform(-8, 8), side * 28.0, top + 1.5), (0.0 if side < 0 else 180.0) + rnd.uniform(-8, 8), 0.62, folder="Furniture", materials={**materials, **{k: mats["blank_page"] for k, s in enumerate(slots(m)) if s == "page"}})
    z = top + 1.3
    put("chess_set", TABLES[0] + 4.0, 2.0, z, 8.0, 0.92, folder="Furniture")
    put("vintage_microscope", TABLES[1] - 28.0, 34.0, z, 200.0, 1.0, folder="Furniture")
    put("book_encyclopedia_set_01", TABLES[1] + 14.0, 2.0, z, 176.0, 1.0, folder="Furniture")
    put("magnifying_glass_01", TABLES[2] - 40.0, -36.0, z, 40.0, 1.0, folder="Furniture")
    put("seadogs_compass", TABLES[2] + 8.0, -34.0, z, 150.0, 1.3, folder="Furniture")
    put("horse_statue_01", TABLES[2] + 2.0, 6.0, z, 160.0, 1.5, folder="Furniture")
    put("binder_notebook", TABLES[3] + 6.0, -32.0, z, 170.0, 0.8, folder="Furniture")
    put("vintage_spacecraft_instrument", TABLES[3] - 10.0, 12.0, z, 170.0, 1.0, folder="Furniture")
    put("brass_candleholders", TABLES[3] + 40.0, 14.0, z, 30.0, 0.55, name="Circle_022", folder="Furniture")
    # The ledger: the open tag dictionary on its own round table in the middle of the hall.
    put("round_wooden_table_01", 0.0, 0.0, 1.1, 20.0, 0.92, folder="Furniture")
    m, materials = own("ledger", mats)
    place(m, (LEDGER[0], LEDGER[1], LEDGER[2]), LEDGER_YAW, 1.0, folder="Furniture", materials=materials)
    lamp(-6.0, 38.0, LEDGER[2] - 0.6, 0.0, mats, 0.8)

    # On the bookcases, between the windows: marble busts and big vases, each on a small plinth.
    for b in range(1, L.BAYS):
        x = -L.HX + b * L.BAY
        for side in (-1, 1):
            y = side * (L.FRONT + 8.0)
            box(x - 17, x + 17, y - 15, y + 15, L.SHELF_TOP, L.SHELF_TOP + 9, mats["marble"], "Furniture")
            facing = 180.0 if side > 0 else 0.0
            if (b + (side > 0)) % 2:
                put("marble_bust_01", x, y, L.SHELF_TOP + 9, facing + rnd.uniform(-14, 14), 1.35, folder="Furniture")
            else:
                put(("antique_ceramic_vase_01", "brass_vase_01", "antique_ceramic_vase_01")[b % 3], x, y, L.SHELF_TOP + 9, rnd.uniform(0, 360), (1.25, 0.95, 1.25)[b % 3], folder="Furniture")
    # Both ends of the hall.
    put("vintage_grandfather_clock_01", L.HX - 42.0, 0.0, 0.0, 90.0, 1.12, folder="Furniture")
    for y in (-255.0, 255.0):
        put("fancy_picture_frame_02", L.HX - 17.0, y, 150.0, 90.0, 1.55, folder="Furniture")
    put("bronze_whale_statue", L.HX - 180.0, 260.0, 60.0, 60.0, 0.9, folder="Furniture")
    box(L.HX - 222, L.HX - 138, 218, 302, 0, 60, mats["marble"], "Furniture")
    put("horse_head", L.HX - 180.0, -260.0, 100.0, 120.0, 1.7, folder="Furniture")
    box(L.HX - 210, L.HX - 150, -290, -230, 0, 100, mats["marble"], "Furniture")
    ladder, ladder_materials = own("ladder", mats)
    for x, side in LADDERS:
        # The ladder leans towards +y of its own frame; its hooks meet the brass rail in front of the cornice.
        place(ladder, (x, side * (L.FRONT - 15.0 - 72.0), 0.0), 0.0 if side > 0 else 180.0, folder="Furniture", materials=ladder_materials)
    for x in CHANDELIERS:
        put("Chandelier_02", x, 0.0, 640.0, 25.0, 2.3, folder="Furniture")
        rod = place(unreal.load_asset("/Engine/BasicShapes/Cylinder"), (x, 0.0, 965.0), scale=(0.022, 0.022, 3.3), folder="Furniture", materials={0: mats["brass"]})


# --- The shelves ----------------------------------------------------------------------------------------------------------------
# What stands between the books: asset -> (largest scale, how the scan must be turned to face the room, how often).
CURIOS = {
    "lion_head": (0.92, 0, 2), "horse_head": (0.95, 0, 2), "mantel_clock_01": (0.72, 0, 3), "brass_vase_01": (0.60, 0, 2), "brass_vase_02": (0.76, 0, 2),
    "brass_vase_03": (1.9, 0, 2), "brass_pot_01": (1.0, 0, 2), "brass_goblets": (0.78, 0, 2), "antique_ceramic_vase_01": (0.94, 0, 3), "ceramic_vase_01": (1.0, 0, 2),
    "ceramic_vase_02": (1.15, 0, 2), "ceramic_vase_04": (1.1, 0, 2), "vintage_microscope": (1.0, 0, 3), "Camera_01": (1.35, 0, 3), "vintage_video_camera": (1.8, 0, 3),
    "vintage_spacecraft_instrument": (0.80, 0, 2), "vintage_binocular": (1.35, 0, 2), "seadogs_compass": (1.7, 0, 2), "jug_01": (1.25, 0, 2), "filmstrip_projector_8mm": (0.62, 90, 2),
    "vintage_oil_lamp": (0.53, 0, 2), "carved_wooden_elephant": (2.6, 0, 2), "horse_statue_01": (1.7, 0, 3), "alarm_clock_01": (1.6, 0, 3), "marble_bust_01": (0.84, 0, 3),
    "vintage_telephone_wall_clock": (0.84, 0, 2), "bronze_whale_statue": (0.38, 0, 1)}
BOOK_SHARE = 0.66
CLEAR = L.ROW_H - L.LIP - 1.5          # height between two boards


def shelves(mats):
    """The kinds of objects and the 1,002 items, for the director. The items' order and results come from archive_items.json."""
    data = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "archive_items.json"), encoding="utf-8"))["items"]
    rnd = random.Random(2)
    kinds, items = [], []
    books = [f"books_{v:02d}" for v in range(12)]
    book_mats = {k: mats["book_" + k] for k in ("cover", "paper", "gilt", "label")}
    for name in books + list(CURIOS):
        m = mesh(name)
        kind = unreal.GLShelfMesh()
        kind.set_editor_property("mesh", m)
        kind.set_editor_property("materials", [book_mats[s] for s in slots(m)] if name in books else model_materials(m, mats["object"], mats["hidden"]))
        kinds.append((name, m, kind))
    index_of = {name: i for i, (name, _, _) in enumerate(kinds)}
    bag = [k for k, (_, _, often) in CURIOS.items() for _ in range(often)]
    empty = set(random.Random(9).sample(range(L.SLOTS), L.SLOTS - len(data)))      # six slots stay free
    neighbours = {}
    finding = slot = 0
    for name_cell, record in enumerate(data):
        while slot in empty:
            slot += 1
        x, side, z = L.slot_place(slot)
        slot += 1
        near = {neighbours.get((side, round(z), round(x - L.SLOT_W))), neighbours.get((side, round(z - L.ROW_H), round(x)))}
        pool = books if rnd.random() < BOOK_SHARE else bag
        name = rnd.choice([k for k in pool if k not in near])
        neighbours[(side, round(z), round(x))] = name
        _, m, _ = kinds[index_of[name]]
        lo, hi = bounds(m)
        if name in books:
            yaw, scale = (0.0 if side > 0 else 180.0), 1.0
            loc = (x, side * (L.FRONT + 3.0 + rnd.uniform(0.0, 2.5)), z)
        else:
            limit, turn, _ = CURIOS[name]
            scale = min(limit, CLEAR / (hi[2] - lo[2]))
            yaw = (180.0 if side > 0 else 0.0) + turn + rnd.uniform(-22, 22)
            loc = seat(m, x + rnd.uniform(-1.5, 1.5), side * (L.FRONT + 19.0), z, yaw, scale)
        item = unreal.GLShelfItem()
        item.set_editor_property("mesh_index", index_of[name])
        item.set_editor_property("transform", unreal.Transform(unreal.Vector(*loc), unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw), unreal.Vector(scale, scale, scale)))
        item.set_editor_property("card_transform", unreal.Transform(unreal.Vector(x, side * (L.FRONT - 0.35), z - L.LIP / 2), unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0 if side > 0 else 180.0),
                                                                    unreal.Vector(1.0, 1.0, 1.0)))
        item.set_editor_property("asset", record["asset"])
        item.set_editor_property("stock", record["stock"])
        item.set_editor_property("rule", L.RULES.index(record["rule"]) if record["rule"] else -1)
        item.set_editor_property("message", record["message"])
        item.set_editor_property("victim_rule", L.RULES.index(record["victim_rule"]) if record["victim_rule"] else -1)
        item.set_editor_property("name_cell", name_cell)
        if record["rule"]:
            item.set_editor_property("finding_cell", finding)       # the same order as make_textures.findings
            finding += 1
        items.append((item, name, x, side, z, record))
    if finding != FINDINGS:
        raise RuntimeError(f"{finding} findings on the shelves, {FINDINGS} on the cards")
    # Where everything stands, for choosing camera places: the lit items with their finding.
    with open(os.path.join(PROJECT, "Saved", "showcase_slots.json"), "w", encoding="utf-8") as f:
        json.dump([{"asset": r["asset"], "object": n, "x": round(x, 1), "side": s, "z": z, "rule": r["rule"], "stock": r["stock"], "victim": r["victim_rule"], "message": r["message"]}
                   for _, n, x, s, z, r in items], f, indent=0)
    return [k for _, _, k in kinds], [i for i, *_ in items]


def director(mats):
    d = spawn(unreal.GLShowcaseDirector, (0, 0, 0), label="ShowcaseDirector", folder="Gameplay")
    kinds, items = shelves(mats)
    for prop, value in {"meshes": kinds, "items": items, "rule_names": L.RULES, "rule_colors": [unreal.LinearColor(*c, 1.0) for c in L.RULE_COLORS],
                        "card_mesh": mesh("card"), "card_material": mats["card"], "sheet_material": mats["sheet"], "dust_material": mats["dust"], "parameters": COLLECTION,
                        "ledger_location": unreal.Vector(*LEDGER), "hall_extent": unreal.Vector(L.HX, L.WALL, (L.SPRING + L.RISE) / 2),
                        "live_times": [k[0] for k in LIVE], "live_locations": [unreal.Vector(*k[1]) for k in LIVE], "live_targets": [unreal.Vector(*k[2]) for k in LIVE],
                        "live_pass": unreal.Vector2D(*LIVE_PASS)}.items():
        d.set_editor_property(prop, value)
    log(f"{len(items)} items on the shelves, {len(kinds)} kinds of object")


def lighting(mats):
    sky = place(unreal.load_asset("/Engine/BasicShapes/Sphere"), (0, 0, 0), scale=200000.0, label="SkyDome", folder="Lighting", materials={0: mats["sky"]}, shadows=False)
    sky.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    skylight = spawn(unreal.SkyLight, (0, 0, 2000), label="SkyLight", folder="Lighting")
    slc = skylight.light_component
    slc.set_mobility(unreal.ComponentMobility.MOVABLE)
    slc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_CAPTURED_SCENE)
    slc.set_editor_property("real_time_capture", True)
    slc.set_editor_property("intensity", SKYLIGHT_INTENSITY)
    slc.set_editor_property("volumetric_scattering_intensity", 0.12)
    sun = spawn(unreal.DirectionalLight, (0, 0, 1500), (0.0, -SUN_ELEVATION, SUN_AZIMUTH + 180.0), label="Sun", folder="Lighting")
    sc = sun.light_component
    sc.set_mobility(unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", SUN_LUX)
    sc.set_editor_property("use_temperature", True)
    sc.set_editor_property("temperature", SUN_KELVIN)
    sc.set_editor_property("light_source_angle", 0.7)
    sc.set_editor_property("volumetric_scattering_intensity", SUN_FOG)
    sc.set_editor_property("indirect_lighting_intensity", SUN_BOUNCE)
    sc.set_editor_property("dynamic_shadow_distance_movable_light", 6000.0)
    fog = spawn(unreal.ExponentialHeightFog, (0, 0, 0), label="HeightFog", folder="Lighting")
    fc = fog.component
    fc.set_editor_property("fog_density", FOG_DENSITY)
    fc.set_editor_property("fog_height_falloff", 0.02)
    fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.0, 0.0, 0.0, 1.0))
    # Only the volumetric part: the sky outside stays clear. Not 0: the engine then drops the whole fog, volumetric part
    # included (ExponentialHeightFogComponent.cpp:127).
    fc.set_editor_property("fog_max_opacity", 0.001)
    fc.set_editor_property("enable_volumetric_fog", True)
    fc.set_editor_property("volumetric_fog_scattering_distribution", 0.25)
    fc.set_editor_property("volumetric_fog_extinction_scale", VOL_EXTINCTION)
    fc.set_editor_property("volumetric_fog_distance", 4200.0)
    ppv = spawn(unreal.PostProcessVolume, (0, 0, 0), label="PostProcess", folder="Lighting")
    ppv.set_editor_property("unbound", True)
    s = ppv.settings
    for prop, value in POST.items():
        s.set_editor_property("override_" + prop, True)
        s.set_editor_property(prop, value)
    ppv.set_editor_property("settings", s)


def build_map(mats):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if assets.does_asset_exist(MAP):
        assets.delete_asset(MAP)
    if not les.new_level(MAP):
        raise RuntimeError("new_level failed")
    lighting(mats)
    hall(mats)
    furnish(mats)
    director(mats)
    # No pawn is wanted in the hall: the start lies far outside every shot.
    spawn(unreal.PlayerStart, (0, 0, -20000), label="PlayerStart_OutOfView", folder="Gameplay")
    log(f"actors per folder {COUNTS}")
    if not les.save_current_level():
        raise RuntimeError("save_current_level failed")
    log(f"map saved: {MAP}")


# --- Scene data (tuned by looking at preview renders) -----------------------------------------------------------------------------
HDRI = "kloofendal_48d_partly_cloudy_puresky/kloofendal_48d_partly_cloudy_puresky_4k"
FINDINGS = 200
SKY_YAW = 0.0
SKY_INTENSITY = 5.0
SKYLIGHT_INTENSITY = 6.5
SUN_ELEVATION = 27.0
SUN_AZIMUTH = -66.0            # where the sun stands: south, turned a little towards the great window
SUN_LUX = 42.0
SUN_KELVIN = 4700.0
SUN_FOG = 5.0
SUN_BOUNCE = 3.0
FOG_DENSITY = 0.018
VOL_EXTINCTION = 1.0
LAMP_CANDELA = 4.5
ITEM_STRENGTH = 2.0
CARD_STRENGTH = 2.4
TABLES = [-1260.0, -640.0, 640.0, 1260.0]
LEDGER = (0.0, -6.0, 95.5)
LEDGER_YAW = 0.0
LADDERS = [(-1080.0, 1), (420.0, -1), (930.0, 1)]
CHANDELIERS = [-900.0, 0.0, 900.0]
# The live camera: (seconds since the schedule's start, place, point looked at).
LIVE = [(-60.0, (-1610.0, -90.0, 215.0), (0.0, 70.0, 225.0)), (0.0, (-1600.0, -90.0, 215.0), (0.0, 70.0, 225.0)), (6.0, (-1330.0, -170.0, 205.0), (100.0, 170.0, 215.0)),
        (13.0, (-560.0, -245.0, 195.0), (520.0, 330.0, 200.0)), (19.0, (180.0, -235.0, 200.0), (820.0, 380.0, 195.0)), (25.0, (720.0, -120.0, 235.0), (1500.0, 300.0, 205.0)),
        (40.0, (900.0, -80.0, 245.0), (1700.0, 280.0, 205.0))]
LIVE_PASS = (2.0, 19.0)
POST = {
    "dynamic_global_illumination_method": unreal.DynamicGlobalIlluminationMethod.LUMEN,
    "reflection_method": unreal.ReflectionMethod.LUMEN,
    "auto_exposure_method": unreal.AutoExposureMethod.AEM_MANUAL,
    "auto_exposure_apply_physical_camera_exposure": False,
    "auto_exposure_bias": 0.35,
    "local_exposure_shadow_contrast_scale": 0.75,
    "local_exposure_highlight_contrast_scale": 0.85,
    "color_saturation": unreal.Vector4(1.04, 1.04, 1.04, 1.0),
    "color_contrast": unreal.Vector4(1.05, 1.05, 1.05, 1.0),
    "bloom_intensity": 0.55,
    "vignette_intensity": 0.40,
    "film_grain_intensity": 0.05,
    "scene_fringe_intensity": 0.1,
    "lumen_final_gather_quality": 2.0,
    "lumen_reflection_quality": 2.0,
    "lumen_scene_lighting_quality": 2.0,
}


def enable_nanite_on_imported_materials():
    """Interchange's glTF material instances don't carry the Nanite usage flag; without it a cooked or -game run draws the
    default material on every Nanite mesh ("missing usage flag Nanite"). An instance-level usage override fixes that."""
    for path in assets.list_assets(ART, recursive=True, include_folder=False):
        mi = unreal.load_asset(path)
        if isinstance(mi, unreal.MaterialInstanceConstant) and not MEL.has_material_usage(mi, NANITE):
            MEL.set_material_usage_override(mi, NANITE, True, True)
            assets.save_loaded_asset(mi)


def main():
    global COLLECTION, BLACK_LINEAR
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game"], True)
    enable_nanite_on_imported_materials()
    COLLECTION = make_collection()
    BLACK_LINEAR = f"{ART}/beige_wall_001/beige_wall_001_rough_2k"
    oak = dict(res="4k")
    mats = {
        "sky": make_sky(),
        "oak": make_uv_surface("M_SC_Oak", "wood_table_001", (1.75, 1.55, 1.35), (0.26, 0.62), **oak),
        "oak_dark": make_uv_surface("M_SC_OakDark", "wood_table_001", (0.95, 0.85, 0.75), (0.45, 0.8), **oak),
        "parquet": make_uv_surface("M_SC_Parquet", "herringbone_parquet", (0.72, 0.60, 0.47), (0.16, 0.52), "4k", world=260.0),
        "plaster": make_uv_surface("M_SC_Plaster", "beige_wall_001", (0.74, 0.66, 0.52), (0.7, 0.95), lum=0.55, tile=0.5),
        "vault": make_uv_surface("M_SC_Vault", "beige_wall_001", (0.80, 0.73, 0.60), (0.7, 0.95), lum=0.55, tile=0.5),
        "white": make_paint("M_SC_White", (0.78, 0.73, 0.63), 0.55),
        "frame": make_paint("M_SC_WindowFrame", (0.09, 0.075, 0.055), 0.5),
        "brass": make_paint("M_SC_Brass", (0.72, 0.47, 0.18), 0.28, 1.0),
        "marble": make_paint("M_SC_Marble", (0.045, 0.055, 0.048), 0.16),
        "shell": make_plain("M_SC_Shell", (0.02, 0.02, 0.02), 1.0),
        "table_leather": make_uv_surface("M_SC_TableLeather", "brown_leather", (0.030, 0.085, 0.050), (0.35, 0.6), lum=0.075, tile=1.0),
        "carpet": make_carpet(),
        "shade": make_shade("M_SC_ShadeGreen", (0.006, 0.085, 0.022), (0.020, 0.36, 0.055), 1.1),
        "shade_inside": make_shade("M_SC_ShadeInside", (0.8, 0.8, 0.75), (1.0, 0.72, 0.40), 3.0),
        "bulb": make_glow("M_SC_Bulb", (1.0, 0.70, 0.36), 30.0),
        "page": make_page(),
        "blank_page": make_plain("M_SC_BlankPage", (0.62, 0.55, 0.42), 0.9),
        "page_edge": make_plain("M_SC_PageEdge", (0.50, 0.42, 0.29), 0.9),
        "card": make_card(),
        "sheet": make_sheet(),
        "dust": make_dust(),
        "object": make_model_parent(),
        "hidden": make_hidden(),
        **{"book_" + k: make_book(k) for k in ("cover", "paper", "gilt", "label")},
    }
    build_map(mats)


main()
