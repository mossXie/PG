# -*- coding: utf-8 -*-
"""为冷兵器补齐 handling（操控 1—10，越高越轻快）字段。"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
ITEMS_JSON = r"F:\神罚瘟疫\assets\data\items.json"

BY_SUBCATEGORY = {
    "刺刀": 6.0,
    "步兵短刀与近卫军佩剑": 7.0,
    "重骑兵直剑": 5.0,
    "轻骑兵马刀": 6.0,
    "长矛": 4.0,
}
AXE_POLEARM_IDS = {"C30", "C31", "C32", "C33", "C35"}

with open(ITEMS_JSON, encoding="utf-8") as f:
    data = json.load(f)
changed = []
for item_id, item in sorted(data["items"].items()):
    if not item_id.startswith("C"):
        continue
    sub = item.get("subcategory", "")
    if item_id == "C34":
        handling = 8.0
    elif item_id in AXE_POLEARM_IDS:
        handling = 4.0
    else:
        handling = BY_SUBCATEGORY.get(sub, 5.0)
    item.setdefault("stats", {})["handling"] = handling
    changed.append((item_id, handling))
with open(ITEMS_JSON, "w", encoding="utf-8", newline="\n") as f:
    json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=False)
print("handling updated for", len(changed), "cold weapons")
