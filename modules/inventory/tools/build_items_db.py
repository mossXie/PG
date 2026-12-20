# -*- coding: utf-8 -*-
"""
从《腐疫工程包/物品》7 卷 Word 文档生成 327 件物品主表（JSON）。
用法：
  python build_items_db.py
输出：
  F:/神罚瘟疫/assets/data/items.json
  C:/Users/Administrator/Desktop/神罚瘟疫/_preview/specs_L2/items_validation.txt
说明：
  - 名称统一取中文；原文/历史原型放在 original_name 或 note。
  - 重量单位 kg；范围值取中点或按份默认值，缺省值均集中在 WEIGHT_DEFAULTS。
  - 堆叠、耐久、腐坏、可用动作属于 L2-1/L2-2 的工程落地默认值，
    细节见 validate 输出与实现报告。
"""
import json
import os
import re
import sys
from docx import Document

sys.stdout.reconfigure(encoding="utf-8")

SPEC_DIR = r"C:\Users\Administrator\Desktop\腐疫工程包\物品"
OUT_JSON = r"F:\神罚瘟疫\assets\data\items.json"
OUT_VALIDATION = r"C:\Users\Administrator\Desktop\神罚瘟疫\_preview\specs_L2\items_validation.txt"

CATEGORY_NAMES = {
    "weapon": "武器",
    "heavy": "重型装备",
    "ammo": "弹药",
    "clothing": "服饰",
    "equipment": "装具",
    "food": "饮食",
    "medical": "医疗",
    "tool": "工具",
    "material": "材料",
    "currency": "钱币",
    "document": "文件",
    "misc": "杂物",
}

# 按份/按枚/范围等未给出单一数值的重量，统一在此给出工程默认值（kg）。
WEIGHT_DEFAULTS = {
    # 工具与杂物
    "T01": 80.0, "T02": 55.0, "T04": 5.0,
    "T27": 0.5, "T28": 0.5, "T30": 0.05, "T31": 0.05, "T34": 0.05,
    "T35": 20.0, "T36": 0.2, "T37": 0.2, "T38": 0.2, "T39": 0.2,
    "T40": 0.1, "T41": 0.2, "T42": 0.2, "T43": 0.02, "T44": 0.2,
    "T45": 0.2, "T46": 0.05,
    "T60": 0.005, "T61": 0.005, "T62": 0.02, "T75": 0.2,
    # 武器卷 D
    "D01": 0.01, "D02": 0.01, "D03": 0.005, "D04": 7.5,
    "D11": 1.5, "D15": 0.05, "D16": 0.5,
    # 饮食医疗
    "F04": 0.25, "F05": 0.15, "F06": 0.03, "F07": 0.06,
    "F11": 0.12, "F12": 0.05, "F13": 0.1, "F14": 0.15,
    "F16": 0.1, "F17": 0.15, "F18": 0.15, "F20": 0.02,
    "F24": 0.01, "F25": 0.05, "F26": 0.8, "F27": 0.03,
    "F28": 0.4, "F29": 0.35, "F30": 0.03,
    "M03": 0.1, "M16": 0.05, "M17": 0.1, "M18": 0.03,
    "M19": 0.05, "M20": 0.02, "M21": 9.0, "M23": 0.05,
}

SHELF_HOURS = {"短": 12.0, "中": 72.0, "很长": 720.0}

SATIETY_BY_GRADE = {"高": 30.0, "中": 20.0, "低": 10.0, "无": 0.0}
HYDRATION_BY_GRADE = {"高": 35.0, "中": 20.0, "低": 10.0, "无": 0.0}

RAW_INGREDIENTS = {"F04", "F05", "F06", "F07", "F15", "F19", "F25"}
ALCOHOL_IDS = {"F21", "F22", "F23"}


def parse_weight(item_id, raw):
    if item_id in WEIGHT_DEFAULTS:
        return WEIGHT_DEFAULTS[item_id]
    text = raw.strip()
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text.replace(",", "."))]
    if not nums:
        raise ValueError(f"{item_id}: 无法解析重量 {raw!r}")
    if "—" in text or "–" in text or "-" in text:
        if len(nums) >= 2:
            return round((nums[0] + nums[1]) / 2.0, 4)
    return nums[0]


def split_original_name(raw):
    """W1 的“原文（中文）”拆成中文名与原文；其余原样返回。"""
    m = re.match(r"^(.*?)（(.+)）$", raw.strip())
    if m:
        return m.group(2).strip(), m.group(1).strip()
    return raw.strip(), ""


def base_item(item_id, name, category, subcategory, carry, weight_raw, note, volume,
              original_name="", faction=""):
    weight = parse_weight(item_id, weight_raw)
    return {
        "id": item_id,
        "name": name,
        "original_name": original_name,
        "category": category,
        "category_name": CATEGORY_NAMES[category],
        "subcategory": subcategory,
        "volume": volume,
        "faction": faction,
        "carry": carry,
        "weight": weight,
        "weight_raw": weight_raw,
        "stackable": False,
        "stack_limit": 1,
        "durability_max": 0,
        "perishable": False,
        "shelf_life_hours": 0.0,
        "usable": False,
        "use_action": "none",
        "effects": {},
        "note": note.strip(),
    }


def set_stack(item, limit):
    item["stackable"] = True
    item["stack_limit"] = int(limit)


def apply_stack_and_durability(item):
    i = item["id"]
    if i.startswith("W") or i.startswith("C") or i.startswith("H"):
        item["durability_max"] = 100
        return
    if i.startswith("D"):
        n = int(i[1:])
        if n in (5, 6, 7, 8, 9, 10):
            set_stack(item, 30)
        elif 1 <= n <= 3:
            set_stack(item, 20)
        elif n == 11:
            set_stack(item, 5)
        elif 12 <= n <= 14:
            set_stack(item, 50)
        elif n == 15:
            set_stack(item, 30)
        elif n == 16:
            set_stack(item, 5)
        elif n == 23:
            set_stack(item, 10)
        elif n == 24:
            set_stack(item, 10)
        elif n == 25:
            set_stack(item, 20)
        elif n == 26:
            set_stack(item, 10)
        if (17 <= n <= 22) or (27 <= n <= 35):
            item["durability_max"] = 100
        return
    if i.startswith("U"):
        n = int(i[1:])
        if n <= 40:
            item["durability_max"] = 100
        return
    if i.startswith("F"):
        set_stack(item, 10)
        if i in ("F17", "F28", "F29"):
            item["stack_limit"] = 5
        if i == "F26":
            item["stackable"] = False
            item["stack_limit"] = 1
        item["perishable"] = True
        return
    if i.startswith("M"):
        n = int(i[1:])
        if 1 <= n <= 5:
            set_stack(item, 20)
        elif 14 <= n <= 20:
            set_stack(item, 10)
        elif n == 23:
            set_stack(item, 5)
        if (6 <= n <= 13) or n in (21, 22, 25):
            item["durability_max"] = 100
        return
    if i.startswith("T"):
        n = int(i[1:])
        if (1 <= n <= 18) or n in (19, 23, 24, 25) or (27 <= n <= 34):
            item["durability_max"] = 100
        if n in (20, 21, 22, 26, 30, 31, 32, 33, 34, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54):
            set_stack(item, 20)
        elif 27 <= n <= 29:
            set_stack(item, 5)
        elif 36 <= n <= 42:
            set_stack(item, 20)
        elif n == 40:
            set_stack(item, 50)
        elif 55 <= n <= 62:
            set_stack(item, 50)
        elif n in (71, 73, 75):
            set_stack(item, 10)
        elif n in (72, 74):
            set_stack(item, 5)
        return


def apply_food_use(item):
    code = item["id"]
    grade_sat = item["stats"].get("satiety_grade", "无")
    grade_hyd = item["stats"].get("hydration_grade", "无")
    effects = {
        "satiety": SATIETY_BY_GRADE.get(grade_sat, 0.0),
        "hydration": HYDRATION_BY_GRADE.get(grade_hyd, 0.0),
    }
    if code in RAW_INGREDIENTS:
        item["usable"] = False
        item["use_action"] = "none"
        item["effects"] = effects
        return
    if code in ("F21", "F22", "F23", "F24", "F25", "F26"):
        item["use_action"] = "drink"
    else:
        item["use_action"] = "eat"
    item["usable"] = True
    if code == "F08":
        effects["disease_risk"] = 0.25
    if code == "F17":
        effects["disease_risk"] = 0.10
    if code in ALCOHOL_IDS:
        effects["pain"] = -15.0
        effects["fatigue"] = -10.0
        effects["rebound_fatigue"] = 15.0
        effects["rebound_hours"] = 2.0
    if code == "F24":
        effects["fatigue"] = -10.0
        effects["rebound_fatigue"] = 10.0
        effects["rebound_hours"] = 4.0
    if code in ("F28", "F29"):
        effects["fatigue"] = -10.0
    item["effects"] = effects


def parse_w1(doc, items):
    sections = ["法国（含近卫军）", "英国（含英援装备）", "普鲁士", "奥地利", "俄国", "瑞典、莱茵邦联与平民"]
    for ti, section in enumerate(sections):
        for row in doc.tables[ti].rows[1:]:
            cells = [c.text.strip() for c in row.cells]
            if not cells or not re.match(r"^W\d{2}$", cells[0]):
                continue
            item_id, name_raw, faction_role, spec, weight_raw, note = cells
            name, original = split_original_name(name_raw)
            item = base_item(item_id, name, "weapon", "轻武器", "手持", weight_raw, note,
                             "武器卷A 轻武器", original, faction_role)
            item["stats"] = {"caliber": spec, "faction_role": faction_role}
            apply_stack_and_durability(item)
            items[item_id] = item


def parse_w2(doc, items):
    sections = ["刺刀", "步兵短刀与近卫军佩剑", "重骑兵直剑", "轻骑兵马刀", "长矛", "斧、匕首与平民武器"]
    combat = {}
    for row in doc.tables[7].rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        if len(cells) >= 7 and re.match(r"^C\d{2}$", cells[0]):
            damage_match = re.search(r"\d+(?:\.\d+)?", cells[1])
            combat[cells[0]] = {
                "damage": int(float(damage_match.group(0))) if damage_match else 0,
                "damage_type": cells[2],
                "attack_speed": float(cells[3]),
                "reach": cells[4],
                "block": cells[5],
                "noise": float(cells[6]),
            }
    for ti, section in enumerate(sections, start=1):
        for row in doc.tables[ti].rows[1:]:
            cells = [c.text.strip() for c in row.cells]
            if not cells or not re.match(r"^C\d{2}$", cells[0]):
                continue
            item_id, name, faction, spec, weight_raw, prototype = cells[:6]
            item = base_item(item_id, name, "weapon", section, "手持", weight_raw, prototype,
                             "武器卷B 冷兵器", faction=faction)
            item["original_name"] = prototype
            item["stats"] = {"blade_spec": spec}
            if item_id in combat:
                item["stats"].update(combat[item_id])
            apply_stack_and_durability(item)
            items[item_id] = item


def parse_w3(doc, items):
    combat = {}
    for row in doc.tables[2].rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        if len(cells) >= 6 and re.match(r"^H\d{2}$", cells[0]):
            combat[cells[0]] = {
                "range_m": cells[1],
                "rate_of_fire": cells[2],
                "single_reload_seconds": cells[3],
                "dispersion": cells[4],
                "noise": float(cells[5]),
            }
    # 法国火炮（5 列）
    for row in doc.tables[0].rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        if not cells or not re.match(r"^H\d{2}$", cells[0]):
            continue
        item_id, name, caliber, crew, prototype = cells[:5]
        item = base_item(item_id, name, "heavy", "火炮（法国）", "世界对象", "0", prototype,
                         "武器卷C 重型装备", prototype, "法")
        item["weight_raw"] = "世界对象"
        item["stats"] = {"caliber": caliber, "crew_horses": crew}
        item["stats"].update(combat.get(item_id, {}))
        apply_stack_and_durability(item)
        items[item_id] = item
    # 反法联盟火炮（6 列）
    for row in doc.tables[1].rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        if not cells or not re.match(r"^H\d{2}$", cells[0]):
            continue
        item_id, name, faction, caliber, crew, prototype = cells[:6]
        item = base_item(item_id, name, "heavy", "火炮（反法联盟）", "世界对象", "0", prototype,
                         "武器卷C 重型装备", prototype, faction)
        item["weight_raw"] = "世界对象"
        item["stats"] = {"caliber": caliber, "crew_horses": crew}
        item["stats"].update(combat.get(item_id, {}))
        apply_stack_and_durability(item)
        items[item_id] = item
    # 弹种（3 列）
    for row in doc.tables[3].rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        if not cells or not re.match(r"^H\d{2}$", cells[0]):
            continue
        item_id, name, mechanism = cells[:3]
        item = base_item(item_id, name, "heavy", "弹种", "世界对象", "0", mechanism,
                         "武器卷C 重型装备")
        item["weight_raw"] = "世界对象"
        item["stats"] = {"mechanism": mechanism}
        apply_stack_and_durability(item)
        items[item_id] = item
    # 炮具、马车与辎重（4 列）
    for row in doc.tables[4].rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        if not cells or not re.match(r"^H\d{2}$", cells[0]):
            continue
        item_id, name, carry, note = cells[:4]
        item = base_item(item_id, name, "heavy", "炮具、马车与辎重", carry, "0", note,
                         "武器卷C 重型装备")
        item["weight_raw"] = "世界对象"
        item["stats"] = {"function": note}
        apply_stack_and_durability(item)
        items[item_id] = item


def parse_w4(doc, items):
    sections = ["黑火药", "定装弹药", "铅料与铅弹", "铅弹制作工具", "火石与点火", "火药容器", "装填与维护工具"]
    categories = ["ammo", "ammo", "ammo", "tool", "material", "equipment", "tool"]
    for ti, section in enumerate(sections):
        for row in doc.tables[ti].rows[1:]:
            cells = [c.text.strip() for c in row.cells]
            if not cells or not re.match(r"^D\d{2}$", cells[0]):
                continue
            item_id, name, carry, weight_raw, note = cells[:5]
            category = categories[ti]
            item = base_item(item_id, name, category, section, carry, weight_raw, note,
                             "武器卷D 弹药火药与装填维护")
            item["stats"] = {"function": note}
            apply_stack_and_durability(item)
            items[item_id] = item


def parse_u1(doc, items):
    sections = ["头部", "上衣", "下装与鞋", "内衣与识别配件", "骑兵、特殊与平民"]
    for ti, section in enumerate(sections, start=1):
        for row in doc.tables[ti].rows[1:]:
            cells = [c.text.strip() for c in row.cells]
            if not cells or not re.match(r"^U\d{2}$", cells[0]):
                continue
            item_id, name, slot, warmth, protection, weight_raw, note = cells[:7]
            item = base_item(item_id, name, "clothing", section, "穿戴", weight_raw, note,
                             "军服装具卷")
            item["stats"] = {"slot": slot, "warmth": warmth, "protection": protection}
            apply_stack_and_durability(item)
            items[item_id] = item
    for row in doc.tables[6].rows[1:]:
        cells = [c.text.strip() for c in row.cells]
        if not cells or not re.match(r"^U\d{2}$", cells[0]):
            continue
        item_id, name, slot, capacity, weight_raw, note = cells[:6]
        item = base_item(item_id, name, "equipment", "装具", "装具", weight_raw, note,
                         "军服装具卷")
        item["stats"] = {"slot": slot, "capacity_function": capacity}
        apply_stack_and_durability(item)
        items[item_id] = item


def parse_m1(doc, items):
    food_sections = ["主食与碳水", "肉类与蛋白", "蔬果与调料", "饮品", "熟食与油脂"]
    for ti, section in enumerate(food_sections):
        for row in doc.tables[ti].rows[1:]:
            cells = [c.text.strip() for c in row.cells]
            if not cells or not re.match(r"^F\d{2}$", cells[0]):
                continue
            item_id, name, weight_raw, satiety, hydration, shelf, note = cells[:7]
            item = base_item(item_id, name, "food", section, "食用", weight_raw, note,
                             "饮食医疗卷")
            item["stats"] = {"satiety_grade": satiety, "hydration_grade": hydration, "shelf_life": shelf}
            item["shelf_life_hours"] = SHELF_HOURS.get(shelf, 0.0)
            apply_stack_and_durability(item)
            apply_food_use(item)
            items[item_id] = item

    medical_sections = ["敷料与包扎", "外科器械", "药品", "器械容器与固定"]
    for ti, section in enumerate(medical_sections, start=5):
        for row in doc.tables[ti].rows[1:]:
            cells = [c.text.strip() for c in row.cells]
            if not cells or not re.match(r"^M\d{2}$", cells[0]):
                continue
            item_id, name, weight_raw, function = cells[:4]
            item = base_item(item_id, name, "medical", section, "医疗", weight_raw, function,
                             "饮食医疗卷")
            item["stats"] = {"function": function}
            apply_stack_and_durability(item)
            items[item_id] = item

    # 直接可接入身体系统的医疗物品
    for code in ("M01", "M02", "M03", "M04", "M05"):
        item = items[code]
        item["usable"] = True
        item["use_action"] = "bandage"
        item["clean"] = code != "M03"
        item["effects"] = {"bleeding": -30.0}
        item["require_bleeding"] = True
    items["M25"]["usable"] = True
    items["M25"]["use_action"] = "splint"
    items["M25"]["require_injury"] = "leg"

    # 水壶：3 份水，每份 +35 水分
    flask = items["U46"]
    flask["usable"] = True
    flask["use_action"] = "drink_flask"
    flask["container_capacity"] = 3
    flask["effects"] = {"hydration": 35.0}
    flask["require_water"] = True


def parse_t1(doc, items):
    sections = ["工匠工具", "照明与取火", "绳索五金", "材料", "卫生与日用", "钱币", "文件与文书", "平民杂物"]
    categories = ["tool", "tool", "material", "material", "misc", "currency", "document", "misc"]
    for ti, section in enumerate(sections):
        for row in doc.tables[ti].rows[1:]:
            cells = [c.text.strip() for c in row.cells]
            if not cells or not re.match(r"^T\d{2}$", cells[0]):
                continue
            item_id, name, carry, weight_raw, function = cells[:5]
            item = base_item(item_id, name, categories[ti], section, carry, weight_raw, function,
                             "工具杂物贸易卷")
            item["stats"] = {"function": function}
            apply_stack_and_durability(item)
            items[item_id] = item


def main():
    files = {
        "W1": "武器卷A-轻武器（L2-W1）.docx",
        "W2": "武器卷B-冷兵器（L2-W2） (1).docx",
        "W3": "武器卷C-重型装备（L2-W3） (1).docx",
        "W4": "武器卷D-弹药火药与装填维护（L2-W4）.docx",
        "U1": "军服装具卷（L2-U1）.docx",
        "M1": "饮食医疗卷（L2-M1）.docx",
        "T1": "工具杂物贸易卷（L2-T1） (1).docx",
    }
    docs = {k: Document(os.path.join(SPEC_DIR, v)) for k, v in files.items()}
    items = {}
    parse_w1(docs["W1"], items)
    parse_w2(docs["W2"], items)
    parse_w3(docs["W3"], items)
    parse_w4(docs["W4"], items)
    parse_u1(docs["U1"], items)
    parse_m1(docs["M1"], items)
    parse_t1(docs["T1"], items)

    # 价格与产出不在本轮；先确保每个物品具备界面所需字段。
    for item in items.values():
        item.setdefault("original_name", "")
        item.setdefault("faction", "")
        item.setdefault("effects", {})
        item.setdefault("stats", {})

    prefix_counts = {}
    for item_id in items:
        prefix = item_id[0]
        prefix_counts[prefix] = prefix_counts.get(prefix, 0) + 1
    expected = {"W": 35, "C": 35, "H": 32, "D": 35, "U": 60, "F": 30, "M": 25, "T": 75}
    errors = []
    if len(items) != 327:
        errors.append(f"总数 {len(items)} != 327")
    for prefix, count in expected.items():
        if prefix_counts.get(prefix, 0) != count:
            errors.append(f"{prefix} 前缀数量 {prefix_counts.get(prefix, 0)} != {count}")
    ids = sorted(items.keys())
    for i in range(len(ids) - 1):
        if ids[i] == ids[i + 1]:
            errors.append(f"重复 ID: {ids[i]}")
    for item in items.values():
        if not item["name"].strip():
            errors.append(f"{item['id']} 缺少中文名称")
        if not isinstance(item["weight"], (int, float)):
            errors.append(f"{item['id']} 重量不是数值")
        if item["stackable"] and item["stack_limit"] <= 1:
            errors.append(f"{item['id']} 可堆叠但 stack_limit<=1")
        if item["usable"] and item["use_action"] == "none":
            errors.append(f"{item['id']} usable 但无 use_action")
        if item["use_action"] == "eat" and item["effects"].get("satiety", 0) <= 0:
            errors.append(f"{item['id']} 食用但饱腹为 0")
        if item["use_action"] == "drink" and item["effects"].get("hydration", 0) <= 0:
            errors.append(f"{item['id']} 饮用但水分为 0")

    data = {
        "schema_version": 1,
        "source": "《腐疫工程包》物品卷 L2-W1~W4、L2-U1、L2-M1、L2-T1（327 件）",
        "count": len(items),
        "items": {k: items[k] for k in ids},
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=False)

    lines = []
    lines.append("物品数据库生成校验")
    lines.append(f"输出：{OUT_JSON}")
    lines.append(f"总数：{len(items)}（期望 327）")
    lines.append("前缀数量：" + json.dumps(prefix_counts, ensure_ascii=False, sort_keys=True))
    lines.append("分类统计：")
    cat_counts = {}
    for item in items.values():
        cat_counts[item["category_name"]] = cat_counts.get(item["category_name"], 0) + 1
    for k, v in sorted(cat_counts.items()):
        lines.append(f"  {k}: {v}")
    lines.append("可用动作统计：")
    use_counts = {}
    for item in items.values():
        key = item["use_action"] if item["usable"] else "不可直接使用"
        use_counts[key] = use_counts.get(key, 0) + 1
    for k, v in sorted(use_counts.items()):
        lines.append(f"  {k}: {v}")
    lines.append("")
    lines.append("逐件清单：")
    for item in items.values():
        lines.append(
            f"{item['id']} | {item['name']} | {item['category_name']}/{item['subcategory']} | "
            f"{item['weight']}kg | 堆叠 {item['stack_limit'] if item['stackable'] else '否'} | "
            f"耐久 {item['durability_max']} | 腐坏 {item['shelf_life_hours']}h | "
            f"{item['use_action'] if item['usable'] else '-'} | {item['original_name']}"
        )
    lines.append("")
    if errors:
        lines.append("校验失败：")
        lines.extend("  " + e for e in errors)
    else:
        lines.append("校验通过：总数、各卷数量、名称、重量、堆叠与使用动作均有效。")
    os.makedirs(os.path.dirname(OUT_VALIDATION), exist_ok=True)
    with open(OUT_VALIDATION, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))

    print("items:", len(items), "prefix:", json.dumps(prefix_counts, ensure_ascii=False, sort_keys=True))
    print("use:", json.dumps(use_counts, ensure_ascii=False, sort_keys=True))
    if errors:
        print("ERRORS:", *errors, sep="\n  ")
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
