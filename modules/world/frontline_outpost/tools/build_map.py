"""Assemble the fixed 4096x4096 frontline outpost map as a Godot .tscn."""
from __future__ import annotations

import json
import math
from pathlib import Path

from dw_art import OUT, PREVIEW
from build_scenes import Tscn, f, vec, FX_LIGHT, FX_SMOKE, BASE

PIPE = Path(__file__).parent
TERRAIN = f"{BASE}/terrain"


def load_metas():
    b = json.loads((PIPE / "building_meta.json").read_text(encoding="utf-8"))
    n = json.loads((PIPE / "nature_meta.json").read_text(encoding="utf-8"))
    p = json.loads((PIPE / "props_meta.json").read_text(encoding="utf-8"))
    return b, n, p


# ---------------------------------------------------------------------------
# Map data (world coordinates, origin = map center, playable bounds ±2048)
# ---------------------------------------------------------------------------
BUILDINGS = [
    ("command_farmhouse", (120, 40), 0.82),
    ("barn_large", (-960, -240), 0.80),
    ("farmhouse_ruined", (1030, -290), 0.80),
    ("supply_shed", (-690, 570), 0.80),
    ("forge_shed", (700, 515), 0.80),
    ("chapel_ruin", (-180, -1130), 0.84),
    ("watchtower", (1190, 790), 0.84),
    ("cottage_small", (80, 1160), 0.82),
]

CAMP = [
    # flags / focal props
    ("flag_french", (285, 122), 0.92, 0.0),
    ("flag_french", (960, 838), 0.78, 0.0),
    ("campfire", (30, 352), 1.0, 0.0),
    ("campfire", (520, 675), 0.90, 0.0),
    ("brazier", (-35, -1052), 0.95, 0.0),
    ("brazier", (1055, 892), 0.95, 0.0),
    ("lantern_post", (-150, 650), 0.95, 0.0),
    ("lantern_post", (575, 560), 0.90, 0.0),
    ("lantern_post", (-255, -760), 0.92, 0.0),
    ("lantern_post", (215, 1010), 0.90, 0.0),
    # tents
    ("tent_a", (382, 500), 0.90, 0.0),
    ("tent_b", (305, 318), 0.84, 0.0),
    ("tent_b", (305, 812), 0.84, 0.06),
    # supply stacks around headquarters
    ("crate_stack", (-165, 150), 0.92, 0.0),
    ("barrel_a", (-232, 196), 0.90, 0.0),
    ("barrel_b", (-142, 212), 0.90, 0.0),
    ("sack_pile", (-62, 196), 0.90, 0.0),
    ("crate_a", (250, 82), 0.84, 0.0),
    ("crate_b", (322, 205), 0.82, 0.0),
    ("barrel_a", (352, 238), 0.82, 0.0),
    ("crate_a", (400, 704), 0.80, 0.1),
    ("sack_single", (456, 642), 0.85, -0.1),
    ("cannonballs", (632, 646), 0.9, 0.0),
    ("crate_stack", (-610, 690), 0.82, 0.0),
    ("barrel_b", (-460, 655), 0.85, 0.0),
    ("sack_pile", (-512, 700), 0.80, 0.0),
    ("supply_cart", (-398, 232), 0.80, 0.04),
    ("supply_cart", (852, 610), 0.74, -0.06),
    ("cannon", (-350, 472), 0.88, 0.0),
    ("cannon", (748, 888), 0.86, -0.12),
    ("woodpile", (886, 546), 0.80, 0.0),
    ("well", (360, 1006), 0.82, 0.0),
    ("signpost", (195, 722), 0.86, 0.0),
    # graveyard beside the chapel
    ("grave_stone_a", (-500, -1065), 0.88, 0.0),
    ("grave_cross_a", (-556, -1004), 0.90, 0.0),
    ("grave_stone_b", (-455, -985), 0.90, 0.0),
    ("grave_cross_b", (-390, -1050), 0.86, 0.0),
    ("grave_mound", (-495, -940), 0.95, 0.0),
    ("grave_mound", (-610, -1074), 0.95, 0.0),
    ("grave_stone_b", (96, -1050), 0.88, 0.0),
    ("grave_cross_a", (155, -1080), 0.88, 0.0),
    ("grave_mound", (130, -990), 0.95, 0.0),
    ("grave_cross_b", (198, -1020), 0.86, 0.0),
    ("grave_stone_a", (58, -965), 0.86, 0.0),
]

FORTIFICATIONS = [
    ("sandbag_wall_a", (-185, 885), 0.95, 0.03),
    ("sandbag_wall_b", (252, 890), 0.95, -0.05),
    ("cheval_de_frise", (35, 922), 0.92, 0.0),
    ("cheval_de_frise", (-485, 756), 0.85, -0.18),
    ("cheval_de_frise", (832, 706), 0.85, 0.14),
    ("sandbag_wall_b", (760, 736), 0.90, -0.16),
    ("sandbag_wall_a", (-822, 302), 0.85, 0.10),
    ("fence_a", (-1400, -420), 1.0, 0.03),
    ("fence_a", (-1450, -250), 1.0, 0.04),
    ("fence_broken", (-1300, -580), 1.0, -0.05),
    ("fence_a", (250, 1238), 1.0, 0.0),
    ("fence_broken", (426, 1246), 1.0, 0.03),
    ("fence_a", (560, 1216), 1.0, -0.04),
    ("fence_a", (1300, 222), 1.0, 0.02),
    ("fence_broken", (1310, 392), 1.0, -0.03),
    ("fence_a", (-1172, 1342), 1.0, 0.02),
    ("fence_broken", (-1200, 1472), 1.0, -0.04),
    ("fence_a", (530, -852), 1.0, 0.06),
]

# nature: (variant, (x, y), scale, rotation_radians)
TREES = [
    ("tree_ancient", (-1620, -1040), 1.05, 0.0),
    ("tree_b", (-1740, -810), 1.00, 0.0),
    ("tree_a", (-1480, -1310), 0.95, 0.0),
    ("tree_d", (-1780, -1190), 0.95, 0.0),
    ("tree_b", (-1180, -1630), 1.05, 0.0),
    ("tree_c", (-820, -1740), 1.00, 0.0),
    ("tree_a", (-1720, -350), 0.95, 0.0),
    ("tree_b", (-1560, 30), 1.00, 0.0),
    ("tree_d", (-1700, 470), 1.00, 0.0),
    ("tree_a", (-1560, 900), 1.05, 0.0),
    ("tree_c", (-1740, 1290), 1.00, 0.0),
    ("tree_ancient", (-1480, 1500), 1.00, 0.0),
    ("tree_c", (-1180, 1740), 0.95, 0.0),
    ("tree_a", (-820, 1800), 1.00, 0.0),
    ("tree_d", (-1100, 1150), 0.95, 0.0),
    ("tree_b", (-1250, 820), 0.95, 0.0),
    ("tree_c", (-1430, 520), 0.95, 0.0),
    ("tree_b", (-1180, -350), 0.95, 0.0),
    ("tree_a", (-1020, -1330), 0.95, 0.0),
    ("tree_d", (-700, -1250), 0.90, 0.0),
    ("tree_c", (-620, -1050), 0.90, 0.0),
    ("tree_d", (-380, -1810), 0.95, 0.0),
    ("tree_b", (10, -1760), 0.95, 0.0),
    ("tree_a", (390, -1700), 1.05, 0.0),
    ("tree_c", (760, -1480), 0.95, 0.0),
    ("tree_d", (1080, -1500), 0.95, 0.0),
    ("tree_ancient", (1500, -1300), 1.00, 0.0),
    ("tree_b", (1710, -1030), 1.00, 0.0),
    ("tree_a", (1650, -600), 0.95, 0.0),
    ("tree_c", (1700, -180), 0.95, 0.0),
    ("tree_b", (1580, 230), 1.00, 0.0),
    ("tree_d", (1720, 700), 1.00, 0.0),
    ("tree_a", (1500, 1130), 1.00, 0.0),
    ("tree_ancient", (1600, 1540), 1.00, 0.0),
    ("tree_b", (1180, 1760), 1.00, 0.0),
    ("tree_c", (760, 1800), 0.95, 0.0),
    ("tree_a", (360, 1760), 1.00, 0.0),
    ("tree_d", (-50, 1830), 0.90, 0.0),
    ("tree_d", (188, 1490), 0.90, 0.0),
    ("tree_b", (-380, 1600), 0.95, 0.0),
    ("tree_a", (900, 940), 0.92, 0.0),
    ("tree_d", (1320, 480), 0.90, 0.0),
    ("tree_d", (1490, 100), 0.90, 0.0),
    ("tree_b", (-720, 1120), 0.92, 0.0),
    ("tree_c", (560, 1370), 0.88, 0.0),
    ("tree_a", (-980, 1560), 0.90, 0.0),
    ("tree_b", (1040, 1480), 0.90, 0.0),
    # additional inner forest clumps
    ("tree_c", (-1130, -1080), 0.95, 0.0),
    ("tree_d", (-1150, -900), 0.95, 0.0),
    ("tree_a", (-900, -1130), 0.95, 0.0),
    ("tree_d", (-430, -620), 0.90, 0.0),
    ("tree_b", (-900, 820), 0.95, 0.0),
    ("tree_d", (-1010, 990), 0.95, 0.0),
    ("tree_a", (1430, -880), 0.95, 0.0),
    ("tree_d", (1250, -930), 0.95, 0.0),
    ("tree_d", (1510, 560), 0.95, 0.0),
    ("tree_b", (1180, 1370), 0.92, 0.0),
]


def make_edge_trees():
    """Deterministic deep-forest ring outside the playable bounds (scenery only)."""
    import random
    rng = random.Random(4242)
    out = []
    species = ["tree_a", "tree_b", "tree_a", "tree_c", "tree_b", "tree_c", "tree_d", "tree_ancient"]

    def add(x, y, scale=None):
        out.append((rng.choice(species), (round(x, 1), round(y, 1)),
                    round(scale if scale else rng.uniform(0.92, 1.18), 3), 0.0))

    # Randomised deep-forest ring: four overlapping bands, no tidy rows.
    for _ in range(21):
        x = rng.uniform(-2420, 2420)
        if not (-600 <= x <= -220):  # keep the northern road mouth readable
            add(x, -rng.uniform(2110, 2600), rng.uniform(0.86, 1.25))
    for _ in range(21):
        x = rng.uniform(-2420, 2420)
        if not (-40 <= x <= 360):  # keep the southern road mouth readable
            add(x, rng.uniform(2110, 2600), rng.uniform(0.86, 1.25))
    for _ in range(21):
        add(-rng.uniform(2110, 2600), rng.uniform(-2060, 2060), rng.uniform(0.86, 1.25))
    for _ in range(21):
        add(rng.uniform(2110, 2600), rng.uniform(-2060, 2060), rng.uniform(0.86, 1.25))
    # extra corner thickets to round off the silhouette
    for sx in (-1, 1):
        for sy in (-1, 1):
            for _ in range(3):
                add(sx * rng.uniform(2180, 2600), sy * rng.uniform(2080, 2480), rng.uniform(0.88, 1.20))
    return out


EDGE_TREES = make_edge_trees()

ROCKS = [
    ("rock_a", (-1460, -120), 1.00, 0.15),
    ("rock_b", (-1230, 660), 0.90, -0.2),
    ("rock_a", (1330, 640), 0.90, 0.3),
    ("rock_b", (1460, 890), 0.95, 0.1),
    ("rock_c", (-870, 1210), 0.90, 0.0),
    ("rock_a", (1140, 1480), 0.95, -0.2),
    ("rock_b", (-500, -1460), 1.00, 0.2),
    ("rock_a", (640, -1300), 0.95, 0.0),
    ("rock_c", (1600, -1470), 0.85, 0.2),
    ("rock_b", (-1560, 1340), 1.00, 0.0),
    ("rock_d", (240, 1380), 0.90, 0.0),
    ("rock_d", (-1060, -1040), 0.90, 0.1),
    ("rock_d", (1310, 250), 0.90, -0.1),
    ("rock_d", (-660, 840), 0.90, 0.3),
    ("rock_b", (900, 1320), 0.90, 0.0),
    ("rock_d", (1560, 1290), 0.85, 0.2),
]

LOGS = [
    ("log_fallen_a", (-1290, 1436), 1.00, 0.25),
    ("log_fallen_b", (840, -1180), 0.90, -0.35),
    ("log_fallen_a", (-920, 1520), 0.90, -0.20),
    ("log_fallen_b", (1480, -1350), 0.95, 0.50),
    ("log_fallen_a", (640, 1260), 0.85, 0.90),
    ("log_fallen_b", (-1200, -700), 0.90, -0.60),
]

STUMPS = [
    ("stump_a", (-360, 1470), 0.90, 0.0),
    ("stump_b", (1340, 1260), 0.90, 0.0),
    ("stump_a", (-1170, -860), 0.85, 0.0),
    ("stump_b", (770, 1350), 0.85, 0.0),
    ("stump_a", (1440, 120), 0.85, 0.0),
    ("stump_b", (590, -1440), 0.90, 0.0),
    ("stump_a", (-750, 1250), 0.80, 0.0),
    ("stump_b", (1280, 1420), 0.85, 0.0),
]

BUSHES = [
    ("bush_bramble_a", (-1360, -260), 1.0, 0.0),
    ("bush_dry_a", (-1500, 250), 0.95, 0.0),
    ("bush_bramble_b", (-1410, 720), 0.95, 0.0),
    ("bush_dry_b", (-1240, 1320), 1.0, 0.0),
    ("bush_bramble_a", (-980, 1500), 0.95, 0.0),
    ("bush_dry_a", (-620, 1660), 0.95, 0.0),
    ("bush_bramble_b", (-300, 1620), 0.95, 0.0),
    ("bush_dry_b", (180, 1560), 0.95, 0.0),
    ("bush_bramble_a", (560, -1630), 1.0, 0.0),
    ("bush_dry_a", (300, -1580), 0.95, 0.0),
    ("bush_bramble_b", (840, -1250), 1.0, 0.0),
    ("bush_dry_b", (1220, -1280), 1.0, 0.0),
    ("bush_bramble_a", (1350, 1040), 0.95, 0.0),
    ("bush_dry_a", (1430, 1320), 0.95, 0.0),
    ("bush_bramble_b", (1020, 1330), 0.95, 0.0),
    ("bush_dry_b", (1470, -260), 0.95, 0.0),
    ("bush_bramble_a", (750, 1180), 0.90, 0.0),
    ("bush_dry_a", (-860, 730), 0.90, 0.0),
    ("bush_bramble_b", (-1550, -520), 1.0, 0.0),
    ("bush_dry_b", (200, -1480), 0.95, 0.0),
    ("bush_bramble_a", (-1280, -1050), 0.95, 0.0),
    ("bush_dry_a", (-90, 1460), 0.9, 0.0),
]

GRASSES = [
    ("grass_tuft_b", (-260, 610), 0.90, 0.0),
    ("grass_dry_a", (190, 760), 0.90, 0.0),
    ("grass_dry_b", (-80, 880), 0.85, 0.0),
    ("grass_tuft_a", (330, 990), 0.90, 0.0),
    ("grass_dry_a", (450, 900), 0.85, 0.0),
    ("grass_tuft_c", (600, 820), 0.80, 0.0),
    ("grass_tuft_b", (-430, 690), 0.90, 0.0),
    ("grass_dry_b", (-500, 420), 0.90, 0.0),
    ("grass_tuft_a", (-300, 300), 0.80, 0.0),
    ("grass_tuft_b", (430, 280), 0.80, 0.0),
    ("grass_dry_a", (630, 180), 0.85, 0.0),
    ("grass_tuft_c", (250, -120), 0.80, 0.0),
    ("grass_tuft_b", (-520, -60), 0.85, 0.0),
    ("grass_dry_a", (-720, 130), 0.85, 0.0),
    ("grass_tuft_a", (-980, 620), 0.90, 0.0),
    ("grass_dry_b", (-1100, 760), 0.90, 0.0),
    ("grass_tuft_b", (1060, 520), 0.85, 0.0),
    ("grass_dry_a", (1210, 650), 0.85, 0.0),
    ("grass_tuft_c", (1250, 860), 0.80, 0.0),
    ("grass_dry_b", (680, 1120), 0.85, 0.0),
    ("grass_tuft_a", (520, 1280), 0.85, 0.0),
    ("grass_tuft_b", (-50, 1220), 0.85, 0.0),
    ("grass_dry_a", (-350, 1300), 0.90, 0.0),
    ("grass_tuft_c", (-920, -60), 0.80, 0.0),
    ("grass_dry_b", (-1170, -640), 0.90, 0.0),
    ("grass_tuft_a", (-560, -1180), 0.85, 0.0),
    ("grass_tuft_b", (250, -1080), 0.85, 0.0),
    ("grass_dry_a", (800, -1050), 0.85, 0.0),
    ("grass_tuft_b", (1280, -800), 0.80, 0.0),
    ("grass_dry_a", (-1550, 1150), 0.80, 0.0),
    ("grass_tuft_b", (1500, 800), 0.85, 0.0),
    ("grass_dry_b", (-1020, 1560), 0.85, 0.0),
    ("grass_tuft_a", (-160, 150), 0.8, 0.0),
    ("grass_dry_a", (350, 1000), 0.8, 0.0),
]

# texture, x, y, scale, rotation_deg, z_index
DECALS = [
    # scorched ground under decals
    ("scorch_c", 1000, -255, 1.25, 12.0, -3810),
    ("scorch_a", -1340, 430, 1.10, -22.0, -3810),
    ("scorch_b", 1400, 300, 1.00, 40.0, -3810),
    ("scorch_a", -1050, -200, 1.00, 55.0, -3810),
    ("scorch_c", 500, -820, 1.00, 28.0, -3810),
    ("scorch_b", 1220, 1180, 1.10, -16.0, -3810),
    ("scorch_a", -600, 1460, 1.00, 48.0, -3810),
    ("scorch_b", 200, 1320, 0.85, -35.0, -3810),
    # shell craters
    ("crater_c", -1320, 440, 1.10, 12.0, -3780),
    ("crater_a", 1400, 330, 1.00, -18.0, -3780),
    ("crater_b", -1410, 1160, 1.05, 28.0, -3780),
    ("crater_b", 850, 1480, 1.00, 6.0, -3780),
    ("crater_c", -1200, -1340, 0.95, 40.0, -3780),
    ("crater_a", 560, -960, 0.90, 12.0, -3780),
    ("crater_b", -450, 1500, 1.00, 52.0, -3780),
    ("crater_a", 1280, 1280, 0.95, 24.0, -3780),
    ("crater_b", -1510, -350, 1.00, 12.0, -3780),
    # puddles
    ("puddle_a", -72, 760, 1.0, 8.0, -3760),
    ("puddle_b", 122, 1280, 1.0, -14.0, -3760),
    ("puddle_a", -482, 168, 0.90, 20.0, -3760),
    ("puddle_b", 592, 262, 0.95, 5.0, -3760),
    ("puddle_a", 762, 1140, 0.90, -8.0, -3760),
    ("puddle_b", -762, -430, 0.90, 16.0, -3760),
    ("puddle_a", 230, -560, 0.85, 12.0, -3760),
    ("puddle_b", -1222, 800, 0.90, -9.0, -3760),
    # rubble
    ("rubble_c", 760, -205, 1.0, 12.0, -3740),
    ("rubble_a", 1000, -138, 1.0, -20.0, -3740),
    ("rubble_b", 1182, -128, 1.0, 35.0, -3740),
    ("rubble_a", -42, -1010, 0.95, 8.0, -3740),
    ("rubble_b", 72, -1000, 0.95, -30.0, -3740),
    ("rubble_c", 560, 700, 0.85, 0.0, -3740),
    ("rubble_a", -922, -118, 0.90, 10.0, -3740),
    ("rubble_b", -702, 432, 0.90, 40.0, -3740),
    ("rubble_c", -382, -1138, 0.80, 20.0, -3740),
    ("rubble_b", 332, -1118, 0.90, -15.0, -3740),
    ("rubble_a", 1165, 700, 0.8, 20.0, -3740),
    ("rubble_c", -1120, 368, 0.85, 35.0, -3740),
]

# texture, x, y, sx, sy, alpha
MIST_LOW = [
    ("mist_a", -1300, 760, 2.2, 1.5, 0.45),
    ("mist_b", 1180, 1080, 2.0, 1.4, 0.42),
    ("mist_c", 40, -1500, 2.4, 1.5, 0.38),
    ("mist_a", 1350, -1000, 2.0, 1.4, 0.38),
    ("mist_b", -1450, -1250, 2.2, 1.5, 0.42),
    ("mist_c", -150, 1680, 2.2, 1.2, 0.36),
    ("mist_b", -280, 930, 1.3, 0.75, 0.30),
    ("mist_c", 800, 565, 1.2, 0.70, 0.26),
    ("mist_a", -850, -830, 1.5, 0.9, 0.30),
    ("mist_c", -620, 300, 1.4, 0.85, 0.32),
    ("mist_c", 180, 760, 1.4, 0.80, 0.32),
    ("mist_a", 520, 930, 1.3, 0.75, 0.30),
    ("mist_b", 680, 240, 1.2, 0.75, 0.30),
]

MIST_HIGH = [
    ("mist_a", -1500, 200, 1.5, 1.9, 0.20),
    ("mist_b", 1500, 500, 1.5, 1.9, 0.20),
    ("mist_c", 300, -1650, 2.2, 1.2, 0.20),
    ("mist_a", -500, 1620, 2.2, 1.2, 0.19),
    ("mist_b", -1100, -1000, 1.5, 1.2, 0.17),
    ("mist_c", 1200, -1000, 1.6, 1.2, 0.17),
]


def camel(name: str) -> str:
    return "".join(p.title() for p in name.split("_"))


def main():
    bmeta, nmeta, pmeta = load_metas()
    sc = Tscn("Node2D", "FrontlineOutpost")
    sc.root_props(["visibility_layer = 2"])
    # --- ground ---
    ground_id = sc.ext("Texture2D", f"{TERRAIN}/ground.png")
    overlay_id = sc.ext("Texture2D", f"{TERRAIN}/ground_overlay.png")
    unshaded = sc.sub("CanvasItemMaterial", "light_mode = 1", "MistMat")
    sc.node("Polygon2D", "Ground", ".", [
        "z_index = -4000", "visibility_layer = 2", "texture_repeat = 2",
        f"texture = ExtResource(\"{ground_id}\")",
        "polygon = PackedVector2Array(-5200, -5200, 5200, -5200, 5200, 5200, -5200, 5200)",
        "uv = PackedVector2Array(0, 0, 10400, 0, 10400, 10400, 0, 10400)",
    ])
    sc.node("Sprite2D", "GroundOverlay", ".", [
        "z_index = -3900", "visibility_layer = 2", "position = Vector2(0, 0)",
        "scale = Vector2(2, 2)", "texture = ExtResource(\"" + overlay_id + "\")",
    ])
    surround_id = sc.ext("Texture2D", f"{TERRAIN}/forest_surround.png")
    sc.node("Sprite2D", "ForestSurround", ".", [
        "z_index = -3895", "visibility_layer = 2", "position = Vector2(0, 0)",
        "scale = Vector2(8, 8)", "texture = ExtResource(\"" + surround_id + "\")",
    ])
    # --- decals ---
    cnt = {}
    for i, (tex, x, y, s, rot, z) in enumerate(DECALS):
        tid = sc.ext("Texture2D", f"{TERRAIN}/{tex}.png")
        cnt[tex] = cnt.get(tex, 0) + 1
        sc.node("Sprite2D", f"Decal_{camel(tex)}_{cnt[tex]:02d}", ".", [
            f"z_index = {z}", f"position = {vec(x, y)}", f"rotation = {f(math.radians(rot))}",
            f"scale = {vec(s, s)}", f"texture = ExtResource(\"{tid}\")", "visibility_layer = 2",
        ])
    # --- mist ---
    for layer_name, data, z in (("Low", MIST_LOW, -3440), ("High", MIST_HIGH, 3100)):
        mc = {}
        for tex, x, y, sx, sy, alpha in data:
            tid = sc.ext("Texture2D", f"{BASE}/fx/{tex}.png")
            mc[tex] = mc.get(tex, 0) + 1
            sc.node("Sprite2D", f"Mist{layer_name}_{camel(tex)}_{mc[tex]:02d}", ".", [
                f"z_index = {z}", f"position = {vec(x, y)}", f"scale = {vec(sx, sy)}",
                f"modulate = Color(0.82, 0.89, 0.85, {f(alpha)})",
                f"texture = ExtResource(\"{tid}\")", f"material = SubResource(\"{unshaded}\")",
                "visibility_layer = 2",
            ])
    # --- helpers for prop instances ---
    def place(scene_path: str, name: str, x: float, y: float, scale=1.0, rot=0.0):
        eid = sc.ext("PackedScene", scene_path)
        props = [f"position = {vec(x, y)}", f"z_index = {int(round(y))}"]
        if abs(scale - 1.0) > 1e-5:
            props.append(f"scale = {vec(scale, scale)}")
        if abs(rot) > 1e-5:
            props.append(f"rotation = {f(rot)}")
        sc.node("", "", None, [])  # placeholder removed below
        sc.nodes.pop()
        sc.nodes.append(f'[node name="{name}" parent="." instance=ExtResource("{eid}")]\n' + "\n".join(props))

    # buildings
    for i, (name, (x, y), bscale) in enumerate(BUILDINGS):
        place(f"{BASE}/buildings/{name}.tscn", f"Bld_{camel(name)}", x, y, bscale)
    # fortifications
    fcnt = {}
    for name, (x, y), s, r in FORTIFICATIONS:
        fcnt[name] = fcnt.get(name, 0) + 1
        place(f"{BASE}/fortifications/{name}.tscn", f"Fort_{camel(name)}_{fcnt[name]:02d}", x, y, s, r)
    # camp
    ccnt = {}
    for name, (x, y), s, r in CAMP:
        ccnt[name] = ccnt.get(name, 0) + 1
        place(f"{BASE}/camp/{name}.tscn", f"Camp_{camel(name)}_{ccnt[name]:02d}", x, y, s, r)
    # nature
    ncnt = {}
    for group in (("Tree", TREES), ("Rock", ROCKS), ("Log", LOGS), ("Stump", STUMPS), ("Bush", BUSHES), ("Grass", GRASSES)):
        prefix, entries = group
        for name, (x, y), s, r in entries:
            ncnt[name] = ncnt.get(name, 0) + 1
            place(f"{BASE}/nature/{name}.tscn", f"{prefix}_{camel(name)}_{ncnt[name]:02d}", x, y, s, r)
    # outer forest scenery (direct sprites, no gameplay colliders/occluders)
    ec = {}
    for name, (x, y), s, r in EDGE_TREES:
        nm = nmeta[name]
        tid = sc.ext("Texture2D", f"{BASE}/nature/{name}.png")
        ec[name] = ec.get(name, 0) + 1
        sc.node("Sprite2D", f"EdgeTree_{camel(name)}_{ec[name]:02d}", ".", [
            f"z_index = {int(round(y))}",
            f"scale = {vec(s, s)}", "centered = false",
            f"position = {vec(x - nm['w'] * s / 2, y - nm['anchor_y'] * s)}",
            "modulate = Color(0.84, 0.88, 0.84, 1)",
            f"texture = ExtResource(\"{tid}\")", "visibility_layer = 2",
        ])
    # write
    path = OUT / "frontline_outpost.tscn"
    path.write_text(sc.render(), encoding="utf-8")
    # quick stats for docs/verification
    def light_nodes(meta: dict) -> int:
        if "lights" in meta:
            return len(meta["lights"])
        return 1 if "light" in meta else 0

    lights = sum(light_nodes(m) for m in bmeta.values())
    for name, _pos, _s, _r in CAMP + FORTIFICATIONS:
        lights += light_nodes(pmeta.get(name, {}))
    stats = {
        "buildings": len(BUILDINGS), "fortifications": len(FORTIFICATIONS), "camp_props": len(CAMP),
        "trees": len(TREES), "edge_trees": len(EDGE_TREES), "rocks": len(ROCKS), "logs": len(LOGS), "stumps": len(STUMPS),
        "bushes": len(BUSHES), "grasses": len(GRASSES), "decals": len(DECALS),
        "mist_low": len(MIST_LOW), "mist_high": len(MIST_HIGH),
        "map_lights": lights, "sdf_occluder_rocks": len(ROCKS),
    }
    (PIPE / "map_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False))
    return stats


if __name__ == "__main__":
    main()
