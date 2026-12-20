# -*- coding: utf-8 -*-
"""为 W01 写入开火/装填/近战接入所需的枪械数据（历史口径参考 Fusil An IX）。"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
ITEMS_JSON = r"F:\神罚瘟疫\assets\data\items.json"

W01_STATS = {
    "caliber": ".69 英寸（17.5mm），枪管 113.7cm",
    "faction_role": "法·线列/轻步兵",
    "damage": 85,
    "damage_type": "bullet",
    "range_m": "80 / 200 / 500",
    "dispersion": "1.8°",
    "single_reload_seconds": "8",
    "rate_of_fire": "3",
    "noise": 18.0,
    "mechanism": "燧发滑膛",
    "bayonet_compatible": True,
    "handling": 3.0,
}

with open(ITEMS_JSON, encoding="utf-8") as f:
    data = json.load(f)
item = data["items"]["W01"]
item.setdefault("stats", {}).update(W01_STATS)
with open(ITEMS_JSON, "w", encoding="utf-8", newline="\n") as f:
    json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=False)
print("W01 stats updated:", json.dumps(item["stats"], ensure_ascii=False))
