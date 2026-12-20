"""Author reusable prop scenes and the fixed frontline outpost map scene."""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

from dw_art import OUT

PIPE = Path(__file__).parent
BASE = "res://modules/world/frontline_outpost"


def f(v):
    if isinstance(v, int):
        return str(v)
    s = f"{float(v):.4f}".rstrip("0").rstrip(".")
    return s if s not in ("", "-0") else "0"


def vec(x, y):
    return f"Vector2({f(x)}, {f(y)})"


def col(c, a=1.0):
    return f"Color({f(c[0])}, {f(c[1])}, {f(c[2])}, {f(a)})"


class Tscn:
    def __init__(self, root_type: str, root_name: str, groups=None):
        self.exts = []
        self.ext_ids = {}
        self.subs = []
        self.nodes = []
        self.root_type = root_type
        self.root_name = root_name
        self.groups = groups or []
        self._ext_n = 0
        self._sub_n = 0

    def ext(self, typ: str, path: str) -> str:
        key = (typ, path)
        if key in self.ext_ids:
            return self.ext_ids[key]
        self._ext_n += 1
        rid = f"{self._ext_n}_{Path(path).stem}"
        self.ext_ids[key] = rid
        self.exts.append(f'[ext_resource type="{typ}" path="{path}" id="{rid}"]')
        return rid

    def sub(self, typ: str, props: str, hint: str = "res") -> str:
        self._sub_n += 1
        rid = f"{hint}_{self._sub_n}"
        self.subs.append(f'[sub_resource type="{typ}" id="{rid}"]\n{props}')
        return rid

    def root_props(self, props: list[str]):
        self.root_props_list = props

    def node(self, typ: str, name: str, parent: str | None, props: list[str] | None = None):
        head = f'[node name="{name}" type="{typ}"'
        if parent is not None:
            head += f' parent="{parent}"'
        if parent is None and self.groups:
            head += " groups=[" + ", ".join(f'"{g}"' for g in self.groups) + "]"
        head += "]"
        body = "\n".join(props or [])
        self.nodes.append(head + ("\n" + body if body else ""))

    def render(self) -> str:
        ext_lines = list(self.exts)
        # add smoke/fx texture ext resources lazily done by caller
        steps = 1 + len(self.subs) + len(self.exts)
        parts = [f"[gd_scene load_steps={steps} format=3]"]
        parts += ext_lines
        parts += [""]
        parts += self.subs
        parts += [""]
        root = f'[node name="{self.root_name}" type="{self.root_type}"'
        if self.groups:
            root += " groups=[" + ", ".join(f'"{g}"' for g in self.groups) + "]"
        root += "]\n" + "\n".join(getattr(self, "root_props_list", []))
        parts.append(root.rstrip())
        parts += self.nodes
        return "\n\n".join(parts) + "\n"


FX_LIGHT = f"{BASE}/fx/light_soft.png"
FX_SMOKE = f"{BASE}/fx/smoke_puff.png"
FX_FLAME = f"{BASE}/fx/flame_particle.png"
FX_EMBER = f"{BASE}/fx/ember_particle.png"


def add_smoke_emitter(sc: Tscn, name: str, parent: str, pos, *, ramp_id: str, smoke_tex_id: str,
                      amount=12, lifetime=5.0, scale_min=0.5, scale_max=1.35, direction=(0.2, -1), spread=14.0):
    sc.node("CPUParticles2D", name, parent, [
        f"position = {vec(*pos)}",
        "visibility_layer = 4",
        "z_index = 3",
        "emitting = true",
        f"amount = {amount}",
        f"lifetime = {f(lifetime)}",
        "preprocess = 3.0",
        f"texture = ExtResource(\"{smoke_tex_id}\")",
        "emission_shape = 1",
        "emission_sphere_radius = 8.0",
        f"direction = {vec(*direction)}",
        f"spread = {f(spread)}",
        "gravity = Vector2(5, -12)",
        "initial_velocity_min = 12.0",
        "initial_velocity_max = 26.0",
        f"scale_amount_min = {f(scale_min)}",
        f"scale_amount_max = {f(scale_max)}",
        f"color_ramp = SubResource(\"{ramp_id}\")",
    ])


def add_light(sc: Tscn, name: str, parent: str, pos, energy: float, scale: float, color, light_tex_id: str,
              z: int | None = None):
    props = [f"position = {vec(*pos)}", f"color = {col(color)}", f"energy = {f(energy)}",
             f"texture = ExtResource(\"{light_tex_id}\")", f"texture_scale = {f(scale)}",
             "shadow_enabled = false", "visibility_layer = 2"]
    sc.node("PointLight2D", name, parent, props)


def smoke_ramp(sc: Tscn) -> str:
    return sc.sub("Gradient",
                  "offsets = PackedFloat32Array(0, 0.16, 0.62, 1)\n"
                  "colors = PackedColorArray(0.34, 0.34, 0.33, 0, 0.46, 0.46, 0.44, 0.42, "
                  "0.32, 0.32, 0.31, 0.24, 0.22, 0.22, 0.22, 0)")


def add_fire_fx(sc: Tscn, prefix: str, parent: str, fx_pos, *, with_smoke=True):
    """Full campfire/brazier particle stack. Textures/subresources are added to sc."""
    light_id = sc.ext("Texture2D", FX_LIGHT)
    smoke_id = sc.ext("Texture2D", FX_SMOKE)
    flame_id = sc.ext("Texture2D", FX_FLAME)
    ember_id = sc.ext("Texture2D", FX_EMBER)
    add_mat = sc.sub("CanvasItemMaterial", "blend_mode = 1")
    fire_ramp = sc.sub("Gradient",
                       "offsets = PackedFloat32Array(0, 0.18, 0.5, 0.8, 1)\n"
                       "colors = PackedColorArray(1, 0.92, 0.64, 0, 1, 0.76, 0.30, 0.85, 1, 0.40, 0.08, 0.70, "
                       "0.55, 0.10, 0.02, 0.40, 0.12, 0.02, 0.0, 0)")
    core_ramp = sc.sub("Gradient",
                       "offsets = PackedFloat32Array(0, 0.2, 0.6, 1)\n"
                       "colors = PackedColorArray(1, 0.96, 0.78, 0, 1, 0.86, 0.50, 0.80, 1, 0.58, 0.18, 0.60, "
                       "0.75, 0.22, 0.04, 0)")
    ember_ramp = sc.sub("Gradient",
                        "offsets = PackedFloat32Array(0, 0.1, 0.55, 1)\n"
                        "colors = PackedColorArray(1, 0.92, 0.58, 0, 1, 0.70, 0.30, 1, 1, 0.36, 0.08, 0.8, "
                        "0.3, 0.05, 0.0, 0)")
    smoke_ramp_id = smoke_ramp(sc)
    px, py = fx_pos
    sc.node("CPUParticles2D", f"{prefix}Flames", parent, [
        f"position = {vec(px, py + 12)}", "visibility_layer = 4", "z_index = 4", "emitting = true",
        "amount = 28", "lifetime = 0.58", "preprocess = 0.6", "local_coords = true",
        f"texture = ExtResource(\"{flame_id}\")", "emission_shape = 1", "emission_sphere_radius = 10.0",
        "direction = Vector2(0, -1)", "spread = 24.0", "gravity = Vector2(0, -46)",
        "initial_velocity_min = 14.0", "initial_velocity_max = 42.0",
        "scale_amount_min = 0.20", "scale_amount_max = 0.52",
        f"color_ramp = SubResource(\"{fire_ramp}\")", f"material = SubResource(\"{add_mat}\")",
    ])
    sc.node("CPUParticles2D", f"{prefix}Core", parent, [
        f"position = {vec(px, py + 8)}", "visibility_layer = 4", "z_index = 5", "emitting = true",
        "amount = 10", "lifetime = 0.34", "preprocess = 0.4", "local_coords = true",
        f"texture = ExtResource(\"{flame_id}\")", "emission_shape = 1", "emission_sphere_radius = 5.0",
        "direction = Vector2(0, -1)", "spread = 10.0", "gravity = Vector2(0, -30)",
        "initial_velocity_min = 8.0", "initial_velocity_max = 24.0",
        "scale_amount_min = 0.12", "scale_amount_max = 0.28",
        f"color_ramp = SubResource(\"{core_ramp}\")", f"material = SubResource(\"{add_mat}\")",
    ])
    sc.node("CPUParticles2D", f"{prefix}Embers", parent, [
        f"position = {vec(px, py + 8)}", "visibility_layer = 4", "z_index = 6", "emitting = true",
        "amount = 16", "lifetime = 2.2", "preprocess = 1.2", "local_coords = true",
        f"texture = ExtResource(\"{ember_id}\")", "emission_shape = 1", "emission_sphere_radius = 12.0",
        "direction = Vector2(0, -1)", "spread = 42.0", "gravity = Vector2(4, -18)",
        "initial_velocity_min = 18.0", "initial_velocity_max = 52.0",
        "scale_amount_min = 0.16", "scale_amount_max = 0.46",
        f"color_ramp = SubResource(\"{ember_ramp}\")", f"material = SubResource(\"{add_mat}\")",
    ])
    if with_smoke:
        sc.node("CPUParticles2D", f"{prefix}Smoke", parent, [
            f"position = {vec(px, py - 8)}", "visibility_layer = 4", "z_index = 3", "emitting = true",
            "amount = 14", "lifetime = 4.2", "preprocess = 1.8", "local_coords = true",
            f"texture = ExtResource(\"{smoke_id}\")", "emission_shape = 1", "emission_sphere_radius = 10.0",
            "direction = Vector2(0.25, -1)", "spread = 14.0", "gravity = Vector2(5, -10)",
            "initial_velocity_min = 10.0", "initial_velocity_max = 24.0",
            "scale_amount_min = 0.38", "scale_amount_max = 1.0",
            f"color_ramp = SubResource(\"{smoke_ramp_id}\")",
        ])
    return light_id


def _hex_occluder_pts(cx, cy, hx, hy):
    """A softened, tapered occluder silhouette for organic props (trees, rocks)."""
    return [
        (cx, cy - hy),
        (cx + hx * 0.72, cy - hy * 0.42),
        (cx + hx * 0.86, cy + hy * 0.34),
        (cx + hx * 0.32, cy + hy),
        (cx - hx * 0.32, cy + hy),
        (cx - hx * 0.86, cy + hy * 0.34),
        (cx - hx * 0.72, cy - hy * 0.42),
    ]


def add_collision(sc: Tscn, meta: dict, parent=".", allow_occluder: bool = True, organic: bool = False):
    """Add collision and (optionally) a light occluder for a prop."""
    shape_id = None
    occ_id = None
    if "coll_rect" in meta:
        cw, ch = meta["coll_rect"]
        shape_id = sc.sub("RectangleShape2D", f"size = {vec(cw, ch)}", "Shape")
        sc.node("CollisionShape2D", "CollisionShape2D", parent, [f"position = {vec(0, -ch * 0.5)}", f"shape = SubResource(\"{shape_id}\")"])
        if allow_occluder:
            occ_id = sc.sub("OccluderPolygon2D",
                            f"polygon = PackedVector2Array({f(-cw / 2)}, {f(-ch)}, {f(cw / 2)}, {f(-ch)}, {f(cw / 2)}, 0, {f(-cw / 2)}, 0)",
                            "Occ")
            sc.node("LightOccluder2D", "LightOccluder2D", parent, [f"position = {vec(0, -ch * 0.5)}", f"occluder = SubResource(\"{occ_id}\")", "visibility_layer = 2"])
    elif meta.get("coll_r", 0) > 0:
        r = meta["coll_r"]
        shape_id = sc.sub("CircleShape2D", f"radius = {f(r)}", "Shape")
        sc.node("CollisionShape2D", "CollisionShape2D", parent, [f"position = {vec(0, -r * 0.55)}", f"shape = SubResource(\"{shape_id}\")"])
        if allow_occluder and "occ_half" in meta:
            hx, hy = meta["occ_half"]
            oy = meta.get("occ_y", -hy)
            if organic:
                pts = _hex_occluder_pts(0, oy, hx, hy)
            else:
                pts = [(-hx, oy - hy), (hx, oy - hy), (hx, oy + hy), (-hx, oy + hy)]
            poly = ", ".join(f"{f(x)}, {f(y)}" for x, y in pts)
            occ_id = sc.sub("OccluderPolygon2D", f"polygon = PackedVector2Array({poly})", "Occ")
            sc.node("LightOccluder2D", "LightOccluder2D", parent, [f"occluder = SubResource(\"{occ_id}\")", "visibility_layer = 2"])
    elif allow_occluder and "occ_half" in meta:
        hx, hy = meta["occ_half"]
        oy = meta.get("occ_y", -hy)
        if organic:
            pts = _hex_occluder_pts(0, oy, hx, hy)
        else:
            pts = [(-hx, oy - hy), (hx, oy - hy), (hx, oy + hy), (-hx, oy + hy)]
        poly = ", ".join(f"{f(x)}, {f(y)}" for x, y in pts)
        occ_id = sc.sub("OccluderPolygon2D", f"polygon = PackedVector2Array({poly})", "Occ")
        sc.node("LightOccluder2D", "LightOccluder2D", parent, [f"occluder = SubResource(\"{occ_id}\")", "visibility_layer = 2"])


def add_sprite(sc: Tscn, meta: dict, tex_path: str, parent=".", modulate=None) -> str:
    tex_id = sc.ext("Texture2D", tex_path)
    w, h, ay = meta["w"], meta["h"], meta["anchor_y"]
    props = [
        f"texture = ExtResource(\"{tex_id}\")", "centered = false",
        f"position = {vec(-w / 2, -ay)}", "visibility_layer = 2",
    ]
    if modulate is not None:
        props.append(f"modulate = {col(modulate)}")
    sc.node("Sprite2D", "Visual", parent, props)
    return tex_id


def make_building_scene(name: str, m: dict):
    folder = "buildings"
    sc = Tscn("StaticBody2D", "CommandFarmhouse" if name == "command_farmhouse" else "".join(p.title() for p in name.split("_")),
              groups=["fade_building"])
    sc.root_props(["visibility_layer = 2"])
    add_sprite(sc, m, f"{BASE}/{folder}/{name}.png", modulate=(0.94, 0.95, 0.92))
    # Collision shape only. No ground-footprint LightOccluder2D here:
    # in this 3/4 billboard presentation a footprint occluder blocks line of sight
    # to the building's own tall facade/roof and produces huge black wedges inside
    # the vision filter. Trees and boulders (whose visual mass sits close to their
    # occluder) keep their occluders instead.
    cw, ch = m["coll_w"], m["coll_d"]
    shape_id = sc.sub("RectangleShape2D", f"size = {vec(cw, ch)}", "Shape")
    sc.node("CollisionShape2D", "CollisionShape2D", ".", [f"position = {vec(0, -ch * 0.5)}", f"shape = SubResource(\"{shape_id}\")"])
    if m.get("smoke_anchors"):
        smoke_id = sc.ext("Texture2D", FX_SMOKE)
        ramp_id = smoke_ramp(sc)
        for i, (ax, ay) in enumerate(m["smoke_anchors"]):
            if name == "farmhouse_ruined" and i == 1:
                add_smoke_emitter(sc, f"EmberSmoke{i}", ".", (ax, ay), ramp_id=ramp_id, smoke_tex_id=smoke_id,
                                  amount=10, lifetime=3.4, scale_min=0.35, scale_max=0.95, direction=(0.1, -1), spread=20.0)
            else:
                add_smoke_emitter(sc, f"Smoke{i}", ".", (ax, ay), ramp_id=ramp_id, smoke_tex_id=smoke_id,
                                  amount=12, lifetime=5.0, scale_min=0.5, scale_max=1.35)
    if m.get("lights"):
        light_id = sc.ext("Texture2D", FX_LIGHT)
        for i, l in enumerate(m["lights"]):
            add_light(sc, f"Light{i}", ".", (l["x"], l["y"]), l["energy"], l["scale"], l["color"], light_id)
    path = OUT / folder / f"{name}.tscn"
    path.write_text(sc.render(), encoding="utf-8")
    return path


def make_nature_scene(name: str, m: dict):
    if "occ_half" not in m and m.get("coll_r", 0) <= 0:
        typ, groups = "Node2D", None
    else:
        typ, groups = "StaticBody2D", None
    sc = Tscn(typ, "".join(p.title() for p in name.split("_")), groups=groups)
    if typ == "StaticBody2D":
        sc.root_props(["visibility_layer = 2"])
    if name.startswith("tree_"):
        mod = (0.86, 0.90, 0.86)
    elif name.startswith("bush_"):
        mod = (0.86, 0.91, 0.84)
    elif name.startswith("rock_"):
        mod = (0.98, 0.98, 0.95)
    elif name.startswith("grass_"):
        mod = (0.86, 0.92, 0.84)
    elif name.startswith("log_"):
        mod = (0.90, 0.92, 0.88)
    else:
        mod = (0.90, 0.92, 0.88)
    add_sprite(sc, m, f"{BASE}/nature/{name}.png", modulate=mod)
    allow_occ = name.startswith("rock_")
    is_organic = True
    # Only boulders keep a compact SDF occluder. Trees are mostly see-through branch
    # billboards, and their tall occluder rectangles create long black occlusion wedges
    # through the vision filter whenever the player stands next to one. Keeping compact
    # boulder occluders preserves a believable sight blocker and subtle sun shadows
    # without slicing the screen into black triangles.
    m_occ = dict(m)
    if name.startswith("rock_"):
        m_occ["occ_half"] = (round(m["w"] * 0.160, 1), round(m["h"] * 0.100, 1))
        m_occ["occ_y"] = round(-m["h"] * 0.11, 1)
    add_collision(sc, m_occ, allow_occluder=allow_occ, organic=is_organic)
    path = OUT / "nature" / f"{name}.tscn"
    path.write_text(sc.render(), encoding="utf-8")
    return path


def make_prop_scene(name: str, m: dict):
    is_fort = m.get("category") == "fort"
    folder = "fortifications" if is_fort else "camp"
    has_body = ("coll_rect" in m) or m.get("coll_r", 0) > 0
    sc = Tscn("StaticBody2D" if has_body else "Node2D", "".join(p.title() for p in name.split("_")), groups=None)
    if has_body:
        sc.root_props(["visibility_layer = 2"])
    add_sprite(sc, m, f"{BASE}/{folder}/{name}.png", modulate=(0.93, 0.95, 0.92))
    occ_whitelist = set()
    add_collision(sc, m, allow_occluder=(name in occ_whitelist), organic=False)
    fx = m.get("fx")
    if fx:
        light_id = add_fire_fx(sc, "Fire", ".", m.get("fx_pos", (0, -30)))
        l = m.get("light")
        if l:
            add_light(sc, "Light", ".", (l["x"], l["y"]), l["energy"], l["scale"], l["color"], light_id)
    else:
        l = m.get("light")
        if l:
            light_id = sc.ext("Texture2D", FX_LIGHT)
            add_light(sc, "Light", ".", (l["x"], l["y"]), l["energy"], l["scale"], l["color"], light_id)
    path = OUT / folder / f"{name}.tscn"
    path.write_text(sc.render(), encoding="utf-8")
    return path


def main():
    bmeta = json.loads((PIPE / "building_meta.json").read_text(encoding="utf-8"))
    nmeta = json.loads((PIPE / "nature_meta.json").read_text(encoding="utf-8"))
    pmeta = json.loads((PIPE / "props_meta.json").read_text(encoding="utf-8"))
    tmeta_path = PIPE / "terrain_meta.json"
    tmeta = json.loads(tmeta_path.read_text(encoding="utf-8")) if tmeta_path.exists() else {}

    for n, m in bmeta.items():
        if (OUT / "buildings" / f"{n}.png").exists():
            make_building_scene(n, m)
    for n, m in nmeta.items():
        if (OUT / "nature" / f"{n}.png").exists():
            make_nature_scene(n, m)
    for n, m in pmeta.items():
        if n in ("signpost",) or (OUT / ("fortifications" if m.get("category") == "fort" else "camp") / f"{n}.png").exists():
            make_prop_scene(n, m)
    print("prop scenes built:", len(list(OUT.rglob("*.tscn"))))
    return bmeta, nmeta, pmeta, tmeta


if __name__ == "__main__":
    main()
