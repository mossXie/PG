extends Node

## 玩家背包与快捷栏（L2 物品与界面调整版）。
## 背包为 8×5=40 个固定方格；快捷栏为底部 5 个独立方格，二者都计负重。
## 数据：ItemDB（327 件物品）。身体效果：BodyManager。负重：BodyManager.carry_ratio。
## 本阶段只接通直接可验证的效果：进食、饮水、水壶、包扎、夹板。

signal inventory_changed
signal quickbar_changed
signal item_added(item_id: String, count: int)
signal item_removed(item_id: String, count: int)
signal item_used(item_id: String, action: String)
signal item_dropped(item_id: String, count: int, slot: Dictionary)

const GRID_COLUMNS := 8
const GRID_ROWS := 5
const GRID_SLOTS := 40
const QUICKBAR_SLOTS := 5

const STARTER_BACKPACK := [
	{ "id": "C01", "count": 1 },
	{ "id": "D05", "count": 10 },
]
const STARTER_QUICKBAR := [
	{ "id": "F01", "count": 1 },
	{ "id": "U46", "count": 1, "portions": 3 },
	{ "id": "M01", "count": 1 },
]
const STARTER_EQUIPMENT := [
	{ "slot_id": "body", "id": "U09", "count": 1 },
	{ "slot_id": "weapon_main", "id": "W01", "count": 1 },
]

## 装备栏定义：L2-U1 1.1 的 8 个穿戴槽位（颈为领巾补位），以及肩/腰装具 4 格。
## 肩/腰格合并接受 U1 装具的腰/肩、肩、腰、腰带、附挂、背、背包、小物；
## 鞍/马 属于坐骑装备，留给后续骑乘系统，不塞进人物服饰装备栏。
const EQUIPMENT_SLOT_DEFS := [
	{ "id": "head", "label": "头", "name": "头部", "accept": "头", "group": "body" },
	{ "id": "neck", "label": "颈", "name": "颈部", "accept": "颈", "group": "body" },
	{ "id": "inner", "label": "内衣", "name": "内衣层", "accept": "内衣", "group": "body" },
	{ "id": "body", "label": "身", "name": "身体（上衣/胸甲等）", "accept": "身", "group": "body" },
	{ "id": "outer", "label": "外", "name": "外层（大衣/斗篷）", "accept": "外", "group": "body" },
	{ "id": "hands", "label": "手", "name": "手部", "accept": "手", "group": "body" },
	{ "id": "legs", "label": "腿", "name": "腿部（下装）", "accept": "腿", "group": "body" },
	{ "id": "feet", "label": "脚", "name": "脚部（鞋/靴）", "accept": "脚", "group": "body" },
	{ "id": "gear_1", "label": "肩腰", "name": "肩/腰装具 1", "accept": ["腰/肩", "肩", "腰", "腰带", "附挂", "背", "背包", "小物"], "group": "gear" },
	{ "id": "gear_2", "label": "肩腰", "name": "肩/腰装具 2", "accept": ["腰/肩", "肩", "腰", "腰带", "附挂", "背", "背包", "小物"], "group": "gear" },
	{ "id": "gear_3", "label": "肩腰", "name": "肩/腰装具 3", "accept": ["腰/肩", "肩", "腰", "腰带", "附挂", "背", "背包", "小物"], "group": "gear" },
	{ "id": "gear_4", "label": "肩腰", "name": "肩/腰装具 4", "accept": ["腰/肩", "肩", "腰", "腰带", "附挂", "背", "背包", "小物"], "group": "gear" },
	{ "id": "weapon_main", "label": "主", "name": "主武器（W01）", "accept_item_ids": ["W01"], "group": "weapon" },
	{ "id": "weapon_secondary", "label": "副", "name": "副武器（W01 / 冷兵器）", "accept_item_ids": ["W01"], "accept_subcategories": ["刺刀", "步兵短刀与近卫军佩剑", "重骑兵直剑", "轻骑兵马刀", "长矛", "斧、匕首与平民武器"], "group": "weapon" },
]

const DEFENSE_BY_PROTECTION := {"轻": 1, "中": 2, "重": 3}

const DISEASE_WOUND := "wound_infection"
const DISEASE_DYSENTERY := "dysentery"

## 背包每个槽位：{id, count, durability, freshness_seconds, portions?}，空槽为 {}。
var slots: Array = []
## 快捷栏 5 个槽位，结构与背包槽位一致，空槽为 {}。
var quickbar: Array = []
## 装备栏：slot_id -> 槽位字典（空槽为 {}）。
var equipment: Dictionary = {}
## 当前手持武器槽：weapon_main / weapon_secondary。
var active_weapon_slot: String = "weapon_main"
## 刺刀是否装在主武器上（兼容旧存档的布尔标记）。
var bayonet_attached: bool = false
## 装在主武器上的刺刀物品字典；不占用副武器槽。
var attached_bayonet: Dictionary = {}
## 临时效果：{kind, remaining, amount}
var active_effects: Array = []

var _rng: RandomNumberGenerator = RandomNumberGenerator.new()

func _ready() -> void:
	_rng.randomize()
	TimeManager.time_advanced.connect(_on_time_advanced)
	BodyManager.stats_changed.connect(_on_body_stats_changed)
	reset_to_initial()

# =====================================================================
# 容器基础
# =====================================================================

func _make_empty_container(count: int) -> Array:
	var result: Array = []
	for i in range(count):
		var empty := {}
		result.append(empty)
	return result

func _container(container_name: String) -> Array:
	return quickbar if container_name == "quickbar" else slots

func _is_valid_index(container: Array, index: int) -> bool:
	return index >= 0 and index < container.size()

func _is_slot_filled(container: Array, index: int) -> bool:
	if not _is_valid_index(container, index):
		return false
	var slot = container[index]
	return slot is Dictionary and not slot.is_empty()

func reset_to_initial() -> void:
	slots = _make_empty_container(GRID_SLOTS)
	quickbar = _make_empty_container(QUICKBAR_SLOTS)
	equipment = {}
	for def in EQUIPMENT_SLOT_DEFS:
		equipment[String(def["id"])] = {}
	active_weapon_slot = "weapon_main"
	bayonet_attached = false
	attached_bayonet = {}
	active_effects.clear()
	for entry in STARTER_BACKPACK:
		_add_to_container(slots, String(entry["id"]), int(entry["count"]), {})
	for entry in STARTER_QUICKBAR:
		var meta := {}
		if entry.has("portions"):
			meta["portions"] = int(entry["portions"])
		_add_to_container(quickbar, String(entry["id"]), int(entry["count"]), meta)
	for entry in STARTER_EQUIPMENT:
		var slot_id: String = String(entry["slot_id"])
		if equipment.has(slot_id):
			equipment[slot_id] = _make_slot(String(entry["id"]), int(entry["count"]), {})
	_refresh_load()
	_notify_changed()

func _make_slot(item_id: String, count: int, meta: Dictionary) -> Dictionary:
	var data := ItemDB.get_item(item_id)
	var slot := {
		"id": item_id,
		"count": count,
		"durability": float(data.get("durability_max", 0)),
		"freshness_seconds": 0.0,
	}
	if bool(data.get("perishable", false)) and float(data.get("shelf_life_hours", 0.0)) > 0.0:
		slot["freshness_seconds"] = float(data.get("shelf_life_hours", 0.0)) * 3600.0
	if int(data.get("container_capacity", 0)) > 0:
		slot["portions"] = int(meta.get("portions", data.get("container_capacity", 0)))
	if meta.has("portions"):
		slot["portions"] = int(meta["portions"])
	if meta.has("durability"):
		slot["durability"] = float(meta["durability"])
	if meta.has("freshness_seconds"):
		slot["freshness_seconds"] = float(meta["freshness_seconds"])
	if String(data.get("category", "")) == "weapon" and String(data.get("subcategory", "")) == "轻武器":
		slot["loaded"] = bool(meta.get("loaded", true))
	return slot

# =====================================================================
# 查询与负重
# =====================================================================

func get_slot(index: int) -> Dictionary:
	if not _is_valid_index(slots, index):
		return {}
	var slot = slots[index]
	if slot is Dictionary:
		return slot
	return {}

func get_quickbar_cell(index: int) -> Dictionary:
	if not _is_valid_index(quickbar, index):
		return {}
	var slot = quickbar[index]
	if slot is Dictionary:
		return slot
	return {}

func find_equipment_def(slot_id: String) -> Dictionary:
	for def in EQUIPMENT_SLOT_DEFS:
		if String(def["id"]) == slot_id:
			return def
	return {}

func get_equipment_slot(slot_id: String) -> Dictionary:
	if not equipment.has(slot_id):
		return {}
	var slot = equipment[slot_id]
	if slot is Dictionary:
		return slot
	return {}

func can_equip(slot_id: String, item_id: String) -> bool:
	var def: Dictionary = find_equipment_def(slot_id)
	if def.is_empty():
		return false
	var data := ItemDB.get_item(item_id)
	if data.is_empty():
		return false
	if def.has("accept_item_ids") or def.has("accept_categories") or def.has("accept_subcategories"):
		var allowed := false
		if def.has("accept_item_ids") and Array(def["accept_item_ids"]).has(item_id):
			allowed = true
		if def.has("accept_categories") and Array(def["accept_categories"]).has(String(data.get("category", ""))):
			allowed = true
		if def.has("accept_subcategories") and Array(def["accept_subcategories"]).has(String(data.get("subcategory", ""))):
			allowed = true
		return allowed
	var item_slot: String = String(data.get("stats", {}).get("slot", ""))
	if item_slot == "":
		return false
	var accept = def.get("accept", "")
	if accept is Array:
		return accept.has(item_slot)
	return item_slot == String(accept)

func get_grid_size() -> int:
	return GRID_SLOTS

func _occupied_count(container: Array) -> int:
	var count := 0
	for slot in container:
		if slot is Dictionary and not slot.is_empty():
			count += 1
	return count

## 背包已占用格数（不含快捷栏）。
func get_slot_count() -> int:
	return _occupied_count(slots)

func get_quickbar_count() -> int:
	return _occupied_count(quickbar)

func get_total_slot_count() -> int:
	return get_slot_count() + get_quickbar_count()

func get_equipment_count() -> int:
	var count := 0
	for slot in equipment.values():
		if slot is Dictionary and not slot.is_empty():
			count += 1
	return count

func get_item_defense(item_id: String) -> int:
	var protection: String = String(ItemDB.get_item(item_id).get("stats", {}).get("protection", ""))
	return int(DEFENSE_BY_PROTECTION.get(protection, 0))

func get_equipment_defense() -> int:
	var total := 0
	for def in EQUIPMENT_SLOT_DEFS:
		var slot = equipment.get(String(def["id"]), {})
		if slot is Dictionary and not slot.is_empty():
			total += get_item_defense(String(slot.get("id", "")))
	return total

# ---- 武器槽、手持武器与刺刀状态 ----

func get_main_weapon_item_id() -> String:
	return String(get_equipment_slot("weapon_main").get("id", ""))

func get_secondary_weapon_item_id() -> String:
	return String(get_equipment_slot("weapon_secondary").get("id", ""))

func is_firearm_item(item_id: String) -> bool:
	var data := ItemDB.get_item(item_id)
	return String(data.get("category", "")) == "weapon" and String(data.get("subcategory", "")) == "轻武器"

func is_bayonet_item(item_id: String) -> bool:
	return String(ItemDB.get_item(item_id).get("subcategory", "")) == "刺刀"

func is_melee_item(item_id: String) -> bool:
	if item_id == "":
		return false
	var data := ItemDB.get_item(item_id)
	return String(data.get("category", "")) == "weapon" and not is_firearm_item(item_id)

## 冷兵器的攻击模式：thrust=刺、slash=劈砍/钝击；顺序沿用数据的 damage_type。
func get_melee_modes(item_id: String) -> Array:
	if not is_melee_item(item_id):
		return []
	var type: String = String(ItemDB.get_item(item_id).get("stats", {}).get("damage_type", ""))
	var thrust_pos: int = type.find("穿刺")
	var slash_pos: int = type.find("劈砍")
	var blunt_pos: int = type.find("钝击")
	if slash_pos < 0 or (blunt_pos >= 0 and blunt_pos < slash_pos):
		slash_pos = blunt_pos
	var modes: Array = []
	if thrust_pos >= 0 and slash_pos >= 0:
		if thrust_pos < slash_pos:
			modes = ["thrust", "slash"]
		else:
			modes = ["slash", "thrust"]
	elif thrust_pos >= 0:
		modes = ["thrust"]
	elif slash_pos >= 0:
		modes = ["slash"]
	else:
		modes = ["slash"]
	return modes

func get_melee_handling(item_id: String) -> float:
	return float(ItemDB.get_item(item_id).get("stats", {}).get("handling", 5.0))

func main_weapon_supports_bayonet() -> bool:
	var main_id := get_main_weapon_item_id()
	if main_id == "" or not is_firearm_item(main_id):
		return false
	return bool(ItemDB.get_item(main_id).get("stats", {}).get("bayonet_compatible", false))

func is_bayonet_attached() -> bool:
	return bayonet_attached and main_weapon_supports_bayonet() \
		and not attached_bayonet.is_empty() \
		and is_bayonet_item(String(attached_bayonet.get("id", "")))

func get_attached_bayonet_item_id() -> String:
	if is_bayonet_attached():
		return String(attached_bayonet.get("id", ""))
	return ""

## 当前可格挡武器的格挡减伤比例（0—1）：50%→0.5，−20%→0.2，无法格挡→0。
func get_weapon_block_fraction(item_id: String) -> float:
	if item_id == "" or not is_melee_item(item_id):
		return 0.0
	var text: String = String(ItemDB.get_item(item_id).get("stats", {}).get("block", ""))
	if text == "" or text.contains("无法"):
		return 0.0
	text = text.replace("−", "-").replace("—", "-").replace("%", "").strip_edges()
	if not text.is_valid_float():
		return 0.0
	return clampf(absf(float(text)) / 100.0, 0.0, 1.0)

func get_active_weapon_slot() -> String:
	if active_weapon_slot in ["weapon_main", "weapon_secondary"] \
			and not get_equipment_slot(active_weapon_slot).is_empty():
		return active_weapon_slot
	if not get_equipment_slot("weapon_main").is_empty():
		return "weapon_main"
	if not get_equipment_slot("weapon_secondary").is_empty():
		return "weapon_secondary"
	return ""

func get_active_weapon_item_id() -> String:
	var slot_id := get_active_weapon_slot()
	if slot_id == "":
		return ""
	return String(get_equipment_slot(slot_id).get("id", ""))

func get_weapon_loaded(slot_id: String) -> bool:
	var slot := get_equipment_slot(slot_id)
	if slot.is_empty() or not is_firearm_item(String(slot.get("id", ""))):
		return false
	return bool(slot.get("loaded", true))

func set_weapon_loaded(slot_id: String, loaded: bool) -> bool:
	if not equipment.has(slot_id):
		return false
	var slot = equipment[slot_id]
	if not (slot is Dictionary) or slot.is_empty():
		return false
	if not is_firearm_item(String(slot.get("id", ""))):
		return false
	slot["loaded"] = loaded
	_notify_changed()
	return true

func set_active_weapon_slot(slot_id: String) -> bool:
	if slot_id != "weapon_main" and slot_id != "weapon_secondary":
		return false
	if get_equipment_slot(slot_id).is_empty():
		return false
	active_weapon_slot = slot_id
	_notify_changed()
	return true

func cycle_active_weapon() -> bool:
	var main_filled := not get_equipment_slot("weapon_main").is_empty()
	var secondary_filled := not get_equipment_slot("weapon_secondary").is_empty()
	if not main_filled and not secondary_filled:
		return false
	if main_filled and secondary_filled:
		active_weapon_slot = "weapon_secondary" if get_active_weapon_slot() == "weapon_main" else "weapon_main"
	elif main_filled:
		active_weapon_slot = "weapon_main"
	else:
		active_weapon_slot = "weapon_secondary"
	_notify_changed()
	return true

func _ensure_weapon_state() -> void:
	if bayonet_attached and not is_bayonet_attached():
		if not _release_attached_bayonet_to_secondary_or_backpack():
			bayonet_attached = false
	if (active_weapon_slot != "weapon_main" and active_weapon_slot != "weapon_secondary") \
			or get_equipment_slot(active_weapon_slot).is_empty():
		if not get_equipment_slot("weapon_main").is_empty():
			active_weapon_slot = "weapon_main"
		elif not get_equipment_slot("weapon_secondary").is_empty():
			active_weapon_slot = "weapon_secondary"
		else:
			active_weapon_slot = "weapon_main"

func _find_empty_backpack_slot() -> int:
	for i in range(slots.size()):
		if not _is_slot_filled(slots, i):
			return i
	return -1

## 把已装在主武器上的刺刀退回副武器槽；副武器槽被占用时退回背包空格。
## 没有空位则保持附挂，返回 false；调用方自行决定是否报错。
func _release_attached_bayonet_to_secondary_or_backpack() -> bool:
	if attached_bayonet.is_empty():
		bayonet_attached = false
		return false
	var secondary := get_equipment_slot("weapon_secondary")
	if secondary.is_empty():
		equipment["weapon_secondary"] = attached_bayonet
		attached_bayonet = {}
		bayonet_attached = false
		return true
	var index := _find_empty_backpack_slot()
	if index >= 0:
		slots[index] = attached_bayonet
		attached_bayonet = {}
		bayonet_attached = false
		return true
	return false

func hold_bayonet_from_container(container_name: String, index: int) -> bool:
	var container: Array = _container(container_name)
	if not _is_slot_filled(container, index):
		return false
	var item_id: String = String(container[index].get("id", ""))
	if not is_bayonet_item(item_id):
		return false
	return hold_melee_from_container(container_name, index)

func hold_melee_from_container(container_name: String, index: int) -> bool:
	var container: Array = _container(container_name)
	if not _is_slot_filled(container, index):
		return false
	var item_id: String = String(container[index].get("id", ""))
	if not is_melee_item(item_id) or not can_equip("weapon_secondary", item_id):
		return false
	if not equip_from_container(container_name, index, "weapon_secondary"):
		return false
	active_weapon_slot = "weapon_secondary"
	_ensure_weapon_state()
	_notify_changed()
	return true

func hold_equipped_bayonet() -> bool:
	if not is_bayonet_item(get_secondary_weapon_item_id()):
		return false
	return hold_equipped_melee()

func hold_equipped_melee() -> bool:
	if not is_melee_item(get_secondary_weapon_item_id()):
		return false
	active_weapon_slot = "weapon_secondary"
	_ensure_weapon_state()
	_notify_changed()
	return true

func attach_bayonet_from_container(container_name: String, index: int) -> bool:
	if not main_weapon_supports_bayonet():
		return false
	if is_bayonet_attached():
		return false
	var container: Array = _container(container_name)
	if not _is_slot_filled(container, index):
		return false
	var item_id: String = String(container[index].get("id", ""))
	if not is_bayonet_item(item_id):
		return false
	attached_bayonet = container[index].duplicate(true)
	container[index] = {}
	bayonet_attached = true
	active_weapon_slot = "weapon_main"
	_ensure_weapon_state()
	_notify_changed()
	return true

func attach_equipped_bayonet() -> bool:
	if not main_weapon_supports_bayonet() or is_bayonet_attached() \
			or not is_bayonet_item(get_secondary_weapon_item_id()):
		return false
	attached_bayonet = equipment["weapon_secondary"].duplicate(true)
	equipment["weapon_secondary"] = {}
	bayonet_attached = true
	active_weapon_slot = "weapon_main"
	_ensure_weapon_state()
	_notify_changed()
	return true

func detach_bayonet() -> bool:
	if not bayonet_attached:
		return false
	if not _release_attached_bayonet_to_secondary_or_backpack():
		return false
	active_weapon_slot = "weapon_main"
	_ensure_weapon_state()
	_notify_changed()
	return true

func return_bayonet_to_backpack() -> bool:
	if is_bayonet_attached():
		var index := _find_empty_backpack_slot()
		if index < 0:
			return false
		slots[index] = attached_bayonet
		attached_bayonet = {}
		bayonet_attached = false
		_ensure_weapon_state()
		_refresh_load()
		_notify_changed()
		return true
	if not is_bayonet_item(get_secondary_weapon_item_id()):
		return false
	return return_secondary_to_backpack()

func return_secondary_to_backpack() -> bool:
	if get_secondary_weapon_item_id() == "":
		return false
	var index := _find_empty_backpack_slot()
	if index < 0:
		return false
	if not unequip_to_container("weapon_secondary", "backpack", index):
		return false
	_ensure_weapon_state()
	_notify_changed()
	return true

func get_total_item_count() -> int:
	var total := 0
	for container in [slots, quickbar]:
		for slot in container:
			if slot is Dictionary and not slot.is_empty():
				total += int(slot.get("count", 0))
	for slot in equipment.values():
		if slot is Dictionary and not slot.is_empty():
			total += int(slot.get("count", 0))
	if not attached_bayonet.is_empty():
		total += int(attached_bayonet.get("count", 1))
	return total

func find_first_slot(item_id: String) -> int:
	for i in range(slots.size()):
		if _is_slot_filled(slots, i) and String(slots[i].get("id", "")) == item_id:
			return i
	return -1

func find_first_quickbar_slot(item_id: String) -> int:
	for i in range(quickbar.size()):
		if _is_slot_filled(quickbar, i) and String(quickbar[i].get("id", "")) == item_id:
			return i
	return -1

func get_item_count(item_id: String) -> int:
	var total := 0
	for container in [slots, quickbar]:
		for slot in container:
			if slot is Dictionary and String(slot.get("id", "")) == item_id:
				total += int(slot.get("count", 0))
	for slot in equipment.values():
		if slot is Dictionary and String(slot.get("id", "")) == item_id:
			total += int(slot.get("count", 0))
	if not attached_bayonet.is_empty() and String(attached_bayonet.get("id", "")) == item_id:
		total += int(attached_bayonet.get("count", 1))
	return total

func has_inventory_item(item_id: String) -> bool:
	return get_item_count(item_id) > 0

func get_slot_weight(slot: Dictionary) -> float:
	if slot.is_empty():
		return 0.0
	var data := ItemDB.get_item(String(slot.get("id", "")))
	if data.is_empty():
		return 0.0
	return float(data.get("weight", 0.0)) * int(slot.get("count", 1))

func _container_weight(container: Array) -> float:
	var total := 0.0
	for slot in container:
		if slot is Dictionary and not slot.is_empty():
			total += get_slot_weight(slot)
	return total

func get_total_weight() -> float:
	var total: float = _container_weight(slots) + _container_weight(quickbar)
	for slot in equipment.values():
		if slot is Dictionary and not slot.is_empty():
			total += get_slot_weight(slot)
	if not attached_bayonet.is_empty():
		total += get_slot_weight(attached_bayonet)
	return total

func get_capacity() -> float:
	var base: float = BodyManager.get_carry_capacity()
	var multiplier: float = BodyManager.get_carry_capacity_multiplier()
	return max(0.01, base * multiplier)

func get_weight_ratio() -> float:
	return get_total_weight() / get_capacity()

func is_overweight() -> bool:
	return get_weight_ratio() > 1.0

func _refresh_load() -> void:
	BodyManager.set_carry_ratio(get_weight_ratio())

# =====================================================================
# 增加、移除与丢弃
# =====================================================================

func _add_to_container(container: Array, item_id: String, count: int, meta: Dictionary) -> int:
	var data := ItemDB.get_item(item_id)
	var stackable: bool = bool(data.get("stackable", false))
	var stack_limit: int = max(1, int(data.get("stack_limit", 1)))
	var remaining := count
	var added := 0
	if stackable:
		for i in range(container.size()):
			if remaining <= 0:
				break
			if not _is_slot_filled(container, i):
				continue
			var slot: Dictionary = container[i]
			if String(slot.get("id", "")) != item_id:
				continue
			var current: int = int(slot.get("count", 0))
			if current >= stack_limit:
				continue
			var take: int = min(remaining, stack_limit - current)
			slot["count"] = current + take
			if slot.has("freshness_seconds") and meta.has("freshness_seconds"):
				slot["freshness_seconds"] = min(float(slot["freshness_seconds"]), float(meta["freshness_seconds"]))
			remaining -= take
			added += take
	while remaining > 0:
		var empty_index := -1
		for i in range(container.size()):
			if not _is_slot_filled(container, i):
				empty_index = i
				break
		if empty_index < 0:
			break
		var take_one: int = min(remaining, stack_limit) if stackable else 1
		container[empty_index] = _make_slot(item_id, take_one, meta)
		remaining -= take_one
		added += take_one
	return added

## 放入背包方格；返回实际放入的数量。快捷栏是独立容器，不自动拿取。
func add_item(item_id: String, count: int = 1, meta: Dictionary = {}, announce: bool = true) -> int:
	if count <= 0:
		return 0
	var data := ItemDB.get_item(item_id)
	if data.is_empty():
		push_warning("InventoryManager: 未知物品 " + item_id)
		return 0
	var carry: String = String(data.get("carry", ""))
	if carry.begins_with("世界对象") or carry == "固定工作台" or carry.begins_with("可推挽"):
		if announce:
			EventBus.hud_message.emit("%s 为%s，不能放入个人背包。" % [data.get("name", item_id), carry], "warning")
		return 0
	var added := _add_to_container(slots, item_id, count, meta)
	if added > 0:
		_refresh_load()
		item_added.emit(item_id, added)
		_notify_changed()
		if announce:
			EventBus.hud_message.emit("获得：%s ×%d" % [ItemDB.get_item_name(item_id), added], "success")
	elif announce:
		EventBus.hud_message.emit("背包已满，无法放入：%s" % ItemDB.get_item_name(item_id), "warning")
	return added

## 从背包和快捷栏中合计扣除；返回实际扣除数量。
func remove_item(item_id: String, count: int = 1) -> int:
	if count <= 0:
		return 0
	var remaining := count
	var removed := 0
	for container in [slots, quickbar]:
		for i in range(container.size()):
			if remaining <= 0:
				break
			if not _is_slot_filled(container, i):
				continue
			if String(container[i].get("id", "")) != item_id:
				continue
			var have: int = int(container[i].get("count", 0))
			var take: int = min(have, remaining)
			if take >= have:
				container[i] = {}
			else:
				container[i]["count"] = have - take
			remaining -= take
			removed += take
	if remaining > 0:
		for slot_id in equipment.keys():
			if remaining <= 0:
				break
			var eq_slot = equipment[slot_id]
			if not (eq_slot is Dictionary) or eq_slot.is_empty():
				continue
			if String(eq_slot.get("id", "")) != item_id:
				continue
			var eq_have: int = int(eq_slot.get("count", 0))
			var eq_take: int = min(eq_have, remaining)
			if eq_take >= eq_have:
				equipment[slot_id] = {}
			else:
				eq_slot["count"] = eq_have - eq_take
			remaining -= eq_take
			removed += eq_take
	if removed > 0:
		_ensure_weapon_state()
		_refresh_load()
		item_removed.emit(item_id, removed)
		_notify_changed()
	return removed

func _consume_from(container: Array, index: int, amount: int = 1) -> void:
	if not _is_slot_filled(container, index):
		return
	var slot: Dictionary = container[index]
	var item_id: String = String(slot.get("id", ""))
	var left: int = int(slot.get("count", 0)) - amount
	if left <= 0:
		container[index] = {}
	else:
		slot["count"] = left
	_refresh_load()
	item_removed.emit(item_id, amount)
	_notify_changed()

func drop_item(index: int, count: int = 1) -> bool:
	if not _is_slot_filled(slots, index) or count <= 0:
		return false
	var slot: Dictionary = slots[index]
	var item_id: String = String(slot.get("id", ""))
	var have: int = int(slot.get("count", 0))
	var take: int = min(have, count)
	var dropped := slot.duplicate(true)
	dropped["count"] = take
	if take >= have:
		slots[index] = {}
	else:
		slot["count"] = have - take
	_refresh_load()
	_notify_changed()
	item_dropped.emit(item_id, take, dropped)
	EventBus.hud_message.emit("丢弃：%s ×%d" % [ItemDB.get_item_name(item_id), take], "info")
	return true

# =====================================================================
# 拖动：容器内/容器间移动、合并、交换
# =====================================================================

## container_name 为 "backpack" 或 "quickbar"。
## 目标为空则移动；同种可堆叠物合并到上限；否则交换。
func move_between_containers(from_name: String, from_index: int, to_name: String, to_index: int) -> bool:
	var from_array: Array = _container(from_name)
	var to_array: Array = _container(to_name)
	if not _is_valid_index(from_array, from_index) or not _is_valid_index(to_array, to_index):
		return false
	if from_name == to_name and from_index == to_index:
		return false
	if not _is_slot_filled(from_array, from_index):
		return false
	var src: Dictionary = from_array[from_index]
	var src_data := ItemDB.get_item(String(src.get("id", "")))
	if src_data.is_empty():
		return false
	if not _is_slot_filled(to_array, to_index):
		to_array[to_index] = src
		from_array[from_index] = {}
	elif String(to_array[to_index].get("id", "")) == String(src.get("id", "")) \
			and bool(src_data.get("stackable", false)):
		var limit: int = max(1, int(src_data.get("stack_limit", 1)))
		var dst: Dictionary = to_array[to_index]
		var dst_count: int = int(dst.get("count", 0))
		var space: int = max(0, limit - dst_count)
		if space <= 0:
			return false
		var take: int = min(space, int(src.get("count", 0)))
		if take <= 0:
			return false
		dst["count"] = dst_count + take
		var left: int = int(src.get("count", 0)) - take
		if left <= 0:
			from_array[from_index] = {}
		else:
			src["count"] = left
	else:
		from_array[from_index] = to_array[to_index]
		to_array[to_index] = src
	_refresh_load()
	_notify_changed()
	return true

# =====================================================================
# 装备栏
# =====================================================================

## 从背包/快捷栏把物品穿到指定装备栏；目标已有装备时与源槽交换。
func equip_from_container(container_name: String, index: int, slot_id: String) -> bool:
	if container_name != "backpack" and container_name != "quickbar":
		return false
	if find_equipment_def(slot_id).is_empty():
		return false
	if slot_id == "weapon_main" and is_bayonet_attached():
		EventBus.hud_message.emit("主武器上还装着刺刀，请先卸下。", "warning")
		return false
	var container: Array = _container(container_name)
	if not _is_slot_filled(container, index):
		return false
	var src: Dictionary = container[index]
	var item_id: String = String(src.get("id", ""))
	if not can_equip(slot_id, item_id):
		return false
	if equipment.has(slot_id) and equipment[slot_id] is Dictionary and not equipment[slot_id].is_empty():
		var previous: Dictionary = equipment[slot_id]
		equipment[slot_id] = src
		container[index] = previous
	else:
		equipment[slot_id] = src
		container[index] = {}
	_ensure_weapon_state()
	_refresh_load()
	_notify_changed()
	return true

## 把装备栏物品卸到背包/快捷栏；目标格已有物品时，仅当该物品也能穿入此装备栏才交换。
func unequip_to_container(slot_id: String, container_name: String, index: int) -> bool:
	if container_name != "backpack" and container_name != "quickbar":
		return false
	if not equipment.has(slot_id):
		return false
	if slot_id == "weapon_main" and is_bayonet_attached():
		EventBus.hud_message.emit("主武器上还装着刺刀，请先卸下。", "warning")
		return false
	var equipped = equipment[slot_id]
	if not (equipped is Dictionary) or equipped.is_empty():
		return false
	var container: Array = _container(container_name)
	if not _is_valid_index(container, index):
		return false
	if not _is_slot_filled(container, index):
		container[index] = equipped
		equipment[slot_id] = {}
	else:
		var target_item: Dictionary = container[index]
		if not can_equip(slot_id, String(target_item.get("id", ""))):
			return false
		container[index] = equipped
		equipment[slot_id] = target_item
	_ensure_weapon_state()
	_refresh_load()
	_notify_changed()
	return true

# =====================================================================
# 使用
# =====================================================================

func use_slot(index: int) -> String:
	return _use_from(slots, index)

func use_quickbar(index: int) -> String:
	return _use_from(quickbar, index)

func _use_from(container: Array, index: int) -> String:
	if not _is_slot_filled(container, index):
		return "物品不存在。"
	var slot: Dictionary = container[index]
	var item_id: String = String(slot.get("id", ""))
	var data := ItemDB.get_item(item_id)
	if data.is_empty():
		return "物品数据缺失。"
	if not bool(data.get("usable", false)):
		return "“%s”暂无直接使用效果（相关系统将在后续接入）。" % String(data.get("name", item_id))
	var action: String = String(data.get("use_action", "none"))
	var message := ""
	match action:
		"eat", "drink":
			message = _use_food(container, index, slot, data, action)
		"drink_flask":
			message = _use_water_flask(container, index, slot, data)
		"bandage":
			message = _use_bandage(container, index, slot, data)
		"splint":
			message = _use_splint(container, index, slot, data)
		_:
			message = "“%s”暂无直接使用效果。" % String(data.get("name", item_id))
	if message != "":
		EventBus.hud_message.emit(message, "info")
		item_used.emit(item_id, action)
		_notify_changed()
	return message

func _use_food(container: Array, index: int, slot: Dictionary, data: Dictionary, action: String) -> String:
	var item_id: String = String(data.get("id", ""))
	var effects: Dictionary = data.get("effects", {})
	var shelf: float = float(data.get("shelf_life_hours", 0.0))
	var spoiled: bool = bool(data.get("perishable", false)) and shelf > 0.0 \
		and float(slot.get("freshness_seconds", shelf * 3600.0)) <= 0.0
	var satiety_gain: float = max(0.0, float(effects.get("satiety", 0.0)))
	var hydration_gain: float = max(0.0, float(effects.get("hydration", 0.0)))
	var disease_risk: float = float(effects.get("disease_risk", 0.0))
	var prefix := "食用" if action == "eat" else "饮用"
	if spoiled:
		satiety_gain = 10.0 if action == "eat" else 0.0
		hydration_gain = 0.0
		disease_risk = 0.6
		prefix = "食用（已变质）" if action == "eat" else "饮用（已变质）"
	if satiety_gain > 0.0:
		BodyManager.eat(satiety_gain)
	if hydration_gain > 0.0:
		BodyManager.drink(hydration_gain)
	var pain_delta: float = float(effects.get("pain", 0.0))
	if pain_delta != 0.0:
		BodyManager.pain = clampf(BodyManager.pain + pain_delta, 0.0, 100.0)
	var fatigue_delta: float = float(effects.get("fatigue", 0.0))
	if fatigue_delta != 0.0:
		BodyManager.fatigue = clampf(BodyManager.fatigue + fatigue_delta, 0.0, 100.0)
	var rebound: float = float(effects.get("rebound_fatigue", 0.0))
	if rebound > 0.0:
		active_effects.append({
			"kind": "fatigue_rebound",
			"remaining": float(effects.get("rebound_hours", 2.0)) * 3600.0,
			"amount": rebound,
		})
	if disease_risk > 0.0 and _rng.randf() < disease_risk:
		BodyManager.add_disease(DISEASE_DYSENTERY, 10.0)
	_consume_from(container, index, 1)
	var parts := PackedStringArray()
	parts.append("%s：%s" % [prefix, String(data.get("name", item_id))])
	if satiety_gain > 0.0:
		parts.append("饱腹 +%d" % int(satiety_gain))
	if hydration_gain > 0.0:
		parts.append("水分 +%d" % int(hydration_gain))
	if pain_delta != 0.0:
		parts.append("疼痛 %+d" % int(pain_delta))
	if fatigue_delta != 0.0:
		parts.append("疲劳 %+d" % int(fatigue_delta))
	if disease_risk > 0.0:
		parts.append("疾病风险 %d%%" % int(round(disease_risk * 100.0)))
	return "（%s）" % "，".join(parts) if parts.size() > 1 else parts[0]

func _use_water_flask(container: Array, index: int, slot: Dictionary, data: Dictionary) -> String:
	var data_capacity: int = int(data.get("container_capacity", 3))
	var portions: int = int(slot.get("portions", data_capacity))
	if portions <= 0:
		return "水壶已空，需要到水源打水。"
	var hydration_gain: float = float(data.get("effects", {}).get("hydration", 35.0))
	BodyManager.drink(hydration_gain)
	slot["portions"] = portions - 1
	var left_after: int = portions - 1
	_refresh_load()
	_notify_changed()
	if left_after <= 0:
		return "饮水：水壶（水分 +%d，已空）" % int(hydration_gain)
	return "饮水：水壶（水分 +%d，剩余 %d/%d）" % [int(hydration_gain), left_after, data_capacity]

## 返回背包中第一把水壶的方格索引；没有则 -1。
func find_water_flask_in_backpack() -> int:
	return find_first_slot("U46")

func find_water_flask_in_quickbar() -> int:
	return find_first_quickbar_slot("U46")

## 返回水壶剩余份数；没有水壶返回 0。
func get_water_flask_portions() -> int:
	var backpack_idx := find_water_flask_in_backpack()
	if backpack_idx >= 0:
		return int(slots[backpack_idx].get("portions", 0))
	var quick_idx := find_water_flask_in_quickbar()
	if quick_idx >= 0:
		return int(quickbar[quick_idx].get("portions", 0))
	var eq_id := _find_equipment_slot_with_item("U46")
	if eq_id != "":
		return int(get_equipment_slot(eq_id).get("portions", 0))
	return 0

func _find_equipment_slot_with_item(item_id: String) -> String:
	for def in EQUIPMENT_SLOT_DEFS:
		var slot_id: String = String(def["id"])
		var slot = equipment.get(slot_id, {})
		if slot is Dictionary and not slot.is_empty() and String(slot.get("id", "")) == item_id:
			return slot_id
	return ""

func find_equipment_slot_with_item(item_id: String) -> String:
	return _find_equipment_slot_with_item(item_id)

## 返回打水增加的份数；-1 表示没有水壶。
func refill_water_flask() -> int:
	var data := ItemDB.get_item("U46")
	var capacity: int = int(data.get("container_capacity", 3))
	var backpack_idx := find_water_flask_in_backpack()
	if backpack_idx >= 0:
		var slot: Dictionary = slots[backpack_idx]
		var before: int = int(slot.get("portions", 0))
		if before >= capacity:
			return 0
		slot["portions"] = capacity
		_refresh_load()
		_notify_changed()
		return capacity - before
	var quick_idx := find_water_flask_in_quickbar()
	if quick_idx >= 0:
		var quick_slot: Dictionary = quickbar[quick_idx]
		var before_q: int = int(quick_slot.get("portions", 0))
		if before_q >= capacity:
			return 0
		quick_slot["portions"] = capacity
		_refresh_load()
		_notify_changed()
		return capacity - before_q
	var eq_id := _find_equipment_slot_with_item("U46")
	if eq_id != "":
		var eq_slot: Dictionary = equipment[eq_id]
		var before_eq: int = int(eq_slot.get("portions", 0))
		if before_eq >= capacity:
			return 0
		eq_slot["portions"] = capacity
		_refresh_load()
		_notify_changed()
		return capacity - before_eq
	return -1

func _use_bandage(container: Array, index: int, _slot: Dictionary, data: Dictionary) -> String:
	if bool(data.get("require_bleeding", false)) and BodyManager.bleeding <= 0.0:
		return "当前没有需要包扎的流血伤口。"
	var clean: bool = bool(data.get("clean", true))
	BodyManager.apply_bandage(clean)
	_consume_from(container, index, 1)
	var label := "包扎：%s（流血 -30）" % String(data.get("name", "绷带"))
	if not clean:
		label += "；敷料不洁，可能引发伤口感染"
	return label

func _use_splint(container: Array, index: int, _slot: Dictionary, data: Dictionary) -> String:
	var leg_hours: float = float(BodyManager.injuries.get("leg", 0.0))
	if leg_hours <= 0.0:
		return "当前没有需要固定的腿部重伤。"
	BodyManager.heal_injury("leg")
	_consume_from(container, index, 1)
	return "固定：%s（腿部重伤已处理）" % String(data.get("name", "骨折夹板"))

# =====================================================================
# 显示文本
# =====================================================================

func get_slot_display_name(index: int) -> String:
	return get_display_name_for_slot(get_slot(index))

func get_quickbar_display_name(index: int) -> String:
	return get_display_name_for_slot(get_quickbar_cell(index))

func get_display_name_for_slot(slot: Dictionary) -> String:
	if slot.is_empty():
		return ""
	var item_id: String = String(slot.get("id", ""))
	var data := ItemDB.get_item(item_id)
	var name: String = String(data.get("name", item_id))
	if String(data.get("use_action", "")) == "drink_flask":
		name += "（%d/%d）" % [int(slot.get("portions", 0)), int(data.get("container_capacity", 3))]
	elif bool(data.get("perishable", false)) and float(data.get("shelf_life_hours", 0.0)) > 0.0 \
			and float(slot.get("freshness_seconds", 1.0)) <= 0.0:
		name += "（已变质）"
	elif int(slot.get("count", 1)) > 1:
		name += " ×%d" % int(slot.get("count", 1))
	return name

func get_slot_effect_text(index: int) -> String:
	return get_effect_text_for_slot(get_slot(index))

func get_quickbar_effect_text(index: int) -> String:
	return get_effect_text_for_slot(get_quickbar_cell(index))

func get_effect_text_for_slot(slot: Dictionary) -> String:
	if slot.is_empty():
		return ""
	var data := ItemDB.get_item(String(slot.get("id", "")))
	if data.is_empty() or not bool(data.get("usable", false)):
		return ""
	var action: String = String(data.get("use_action", "none"))
	match action:
		"eat", "drink":
			var parts := PackedStringArray()
			var effects: Dictionary = data.get("effects", {})
			if float(effects.get("satiety", 0.0)) > 0.0:
				parts.append("饱腹 +%d" % int(effects["satiety"]))
			if float(effects.get("hydration", 0.0)) > 0.0:
				parts.append("水分 +%d" % int(effects["hydration"]))
			if float(effects.get("pain", 0.0)) != 0.0:
				parts.append("疼痛 %+d" % int(effects["pain"]))
			if float(effects.get("fatigue", 0.0)) != 0.0:
				parts.append("疲劳 %+d" % int(effects["fatigue"]))
			if float(effects.get("disease_risk", 0.0)) > 0.0:
				parts.append("疾病风险 %d%%" % int(round(float(effects["disease_risk"]) * 100.0)))
			return "，".join(parts)
		"drink_flask":
			return "每份水分 +%d，剩余 %d/%d" % [
				int(data.get("effects", {}).get("hydration", 35.0)),
				int(slot.get("portions", 0)),
				int(data.get("container_capacity", 3)),
			]
		"bandage":
			return "流血 -30" + ("（敷料不洁，有感染风险）" if not bool(data.get("clean", true)) else "")
		"splint":
			return "处理腿部重伤"
	return ""

# =====================================================================
# 时间：腐坏与临时效果
# =====================================================================

func _on_time_advanced(game_seconds: float, _sleeping: bool) -> void:
	if game_seconds <= 0.0:
		return
	var spoiled_names := PackedStringArray()
	for container in [slots, quickbar]:
		for slot in container:
			if slot is Dictionary and not slot.is_empty():
				var item_id: String = String(slot.get("id", ""))
				var data := ItemDB.get_item(item_id)
				if data.is_empty() or not bool(data.get("perishable", false)):
					continue
				var shelf: float = float(data.get("shelf_life_hours", 0.0))
				if shelf <= 0.0:
					continue
				var before: float = float(slot.get("freshness_seconds", shelf * 3600.0))
				if before <= 0.0:
					continue
				var after: float = max(0.0, before - game_seconds)
				slot["freshness_seconds"] = after
				if after <= 0.0:
					spoiled_names.append(String(data.get("name", item_id)))
	if not spoiled_names.is_empty():
		EventBus.hud_message.emit("库存中的%s已变质。" % "、".join(spoiled_names), "warning")
		_notify_changed()

	var i := 0
	while i < active_effects.size():
		var effect: Dictionary = active_effects[i]
		effect["remaining"] = float(effect.get("remaining", 0.0)) - game_seconds
		if float(effect["remaining"]) <= 0.0:
			if String(effect.get("kind", "")) == "fatigue_rebound":
				var amount: float = float(effect.get("amount", 0.0))
				BodyManager.fatigue = clampf(BodyManager.fatigue + amount, 0.0, 100.0)
				EventBus.hud_message.emit("提神/酒劲消退，疲劳反跳 +%d。" % int(amount), "warning")
			active_effects.remove_at(i)
		else:
			i += 1

func _on_body_stats_changed() -> void:
	_refresh_load()

# =====================================================================
# 存读档
# =====================================================================

func to_dict() -> Dictionary:
	return {
		"slots": slots.duplicate(true),
		"quickbar": quickbar.duplicate(true),
		"equipment": equipment.duplicate(true),
		"active_weapon_slot": active_weapon_slot,
		"bayonet_attached": bayonet_attached,
		"attached_bayonet": attached_bayonet.duplicate(true),
		"active_effects": active_effects.duplicate(true),
	}

func from_dict(data: Dictionary) -> void:
	var had_weapon_state: bool = data.has("active_weapon_slot") or data.has("bayonet_attached") \
		or data.has("attached_bayonet")
	slots = _make_empty_container(GRID_SLOTS)
	quickbar = _make_empty_container(QUICKBAR_SLOTS)
	equipment = {}
	for def in EQUIPMENT_SLOT_DEFS:
		equipment[String(def["id"])] = {}
	active_weapon_slot = "weapon_main"
	bayonet_attached = false
	attached_bayonet = {}
	active_effects = []

	var raw_slots = data.get("slots", [])
	if raw_slots is Array:
		var count: int = min(raw_slots.size(), GRID_SLOTS)
		for i in range(count):
			var raw_slot = raw_slots[i]
			if raw_slot is Dictionary and not raw_slot.is_empty() and ItemDB.has_item(String(raw_slot.get("id", ""))):
				slots[i] = raw_slot.duplicate(true)

	var raw_quickbar = data.get("quickbar", [])
	if raw_quickbar is Array:
		var q_count: int = min(raw_quickbar.size(), QUICKBAR_SLOTS)
		for i in range(q_count):
			var raw_q = raw_quickbar[i]
			if raw_q is Dictionary and not raw_q.is_empty() and ItemDB.has_item(String(raw_q.get("id", ""))):
				quickbar[i] = raw_q.duplicate(true)

	for raw_effect in data.get("active_effects", []):
		if raw_effect is Dictionary:
			active_effects.append(raw_effect.duplicate(true))
	var raw_equipment = data.get("equipment", {})
	if raw_equipment is Dictionary:
		for def in EQUIPMENT_SLOT_DEFS:
			var eq_id: String = String(def["id"])
			if not raw_equipment.has(eq_id):
				continue
			var raw_eq = raw_equipment[eq_id]
			if raw_eq is Dictionary and not raw_eq.is_empty() \
					and ItemDB.has_item(String(raw_eq.get("id", ""))) \
					and can_equip(eq_id, String(raw_eq.get("id", ""))):
				equipment[eq_id] = raw_eq.duplicate(true)
		# 旧版更细分的装具格（如 gear_waist_1）迁移到新的 4 个肩/腰装具格；
		# 无法放入人物装备栏的（例如旧鞍具/坐骑）退回背包，避免旧存档丢物品。
		for raw_key in raw_equipment.keys():
			var old_key: String = String(raw_key)
			if not find_equipment_def(old_key).is_empty():
				continue
			var old_eq = raw_equipment[raw_key]
			if not (old_eq is Dictionary) or old_eq.is_empty():
				continue
			var old_item_id: String = String(old_eq.get("id", ""))
			if not ItemDB.has_item(old_item_id):
				continue
			var migrated := false
			for def in EQUIPMENT_SLOT_DEFS:
				var new_id: String = String(def["id"])
				if equipment[new_id] is Dictionary and equipment[new_id].is_empty() \
						and can_equip(new_id, old_item_id):
					equipment[new_id] = old_eq.duplicate(true)
					migrated = true
					break
			if not migrated:
				var meta := {}
				if old_eq.has("portions"):
					meta["portions"] = int(old_eq["portions"])
				if old_eq.has("durability"):
					meta["durability"] = float(old_eq["durability"])
				if old_eq.has("freshness_seconds"):
					meta["freshness_seconds"] = float(old_eq["freshness_seconds"])
				_add_to_container(slots, old_item_id, int(old_eq.get("count", 1)), meta)
	active_weapon_slot = String(data.get("active_weapon_slot", active_weapon_slot))
	var raw_attached = data.get("attached_bayonet", {})
	if raw_attached is Dictionary and not raw_attached.is_empty() \
			and ItemDB.has_item(String(raw_attached.get("id", ""))) \
			and is_bayonet_item(String(raw_attached.get("id", ""))):
		attached_bayonet = raw_attached.duplicate(true)
	bayonet_attached = bool(data.get("bayonet_attached", false))
	# 旧存档：刺刀在副武器槽里且标记为已装枪；迁移到附挂存储并释放副武器槽。
	if bayonet_attached and attached_bayonet.is_empty():
		var old_secondary := get_equipment_slot("weapon_secondary")
		if not old_secondary.is_empty() and is_bayonet_item(String(old_secondary.get("id", ""))):
			attached_bayonet = old_secondary.duplicate(true)
			equipment["weapon_secondary"] = {}
	if not attached_bayonet.is_empty() and not bayonet_attached:
		bayonet_attached = true
	if not had_weapon_state:
		_migrate_legacy_primary_weapon()
	_ensure_weapon_state()
	_refresh_load()
	_notify_changed()

func _migrate_legacy_primary_weapon() -> void:
	if not get_equipment_slot("weapon_main").is_empty():
		return
	var index := find_first_slot("W01")
	if index < 0:
		index = find_first_quickbar_slot("W01")
		if index < 0:
			return
		var src_q: Dictionary = quickbar[index]
		quickbar[index] = {}
		equipment["weapon_main"] = src_q
	else:
		var src_b: Dictionary = slots[index]
		slots[index] = {}
		equipment["weapon_main"] = src_b
	if equipment["weapon_main"] is Dictionary and not equipment["weapon_main"].has("loaded"):
		equipment["weapon_main"]["loaded"] = true
	active_weapon_slot = "weapon_main"

func _notify_changed() -> void:
	inventory_changed.emit()
	quickbar_changed.emit()
