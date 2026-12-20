extends Node

## 物品数据库（L2-1）：加载 assets/data/items.json 的 327 件物品主表。
## 只读数据访问；背包、拾取、使用等状态由 InventoryManager 管理。

const ITEMS_PATH := "res://assets/data/items.json"

var _items: Dictionary = {}
var _loaded: bool = false
var _icon_cache: Dictionary = {}
const ICON_DIR := "res://assets/ui/items/"

func _ready() -> void:
	load_items()

func load_items() -> bool:
	_items.clear()
	_loaded = false
	if not FileAccess.file_exists(ITEMS_PATH):
		push_error("ItemDB: 找不到物品数据文件 " + ITEMS_PATH)
		return false
	var file := FileAccess.open(ITEMS_PATH, FileAccess.READ)
	if file == null:
		push_error("ItemDB: 无法打开物品数据文件 " + ITEMS_PATH)
		return false
	var parsed = JSON.parse_string(file.get_as_text())
	if parsed == null:
		push_error("ItemDB: 物品数据文件解析失败 " + ITEMS_PATH)
		return false
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("ItemDB: 物品数据文件根节点不是对象")
		return false
	var raw_items = parsed.get("items", {})
	if typeof(raw_items) != TYPE_DICTIONARY:
		push_error("ItemDB: items 字段不是对象")
		return false
	_items = raw_items
	_loaded = true
	print("ItemDB: 已加载 %d 件物品" % _items.size())
	return true

func is_loaded() -> bool:
	return _loaded

func get_count() -> int:
	return _items.size()

func has_item(item_id: String) -> bool:
	return _items.has(item_id)

## 返回物品定义；调用方只读，不要直接修改返回的字典。
func get_item(item_id: String) -> Dictionary:
	if not _items.has(item_id):
		return {}
	return _items[item_id]

func get_ids() -> Array:
	var ids: Array = _items.keys()
	ids.sort()
	return ids

func get_item_name(item_id: String) -> String:
	var data := get_item(item_id)
	return String(data.get("name", item_id))

func get_category_name(item_id: String) -> String:
	var data := get_item(item_id)
	return String(data.get("category_name", ""))

func get_icon_key(item_id: String) -> String:
	var data := get_item(item_id)
	return String(data.get("icon", "default"))

## 同类型物品共用一张 16×16 像素贴图；找不到时回退 default。
func get_icon_texture(item_id: String) -> Texture2D:
	var key := get_icon_key(item_id)
	if _icon_cache.has(key):
		return _icon_cache[key]
	var path := ICON_DIR + key + ".png"
	if not ResourceLoader.exists(path):
		path = ICON_DIR + "default.png"
	var texture: Texture2D = null
	if ResourceLoader.exists(path):
		texture = load(path) as Texture2D
	_icon_cache[key] = texture
	return texture

## 方格内的简易文字标识：取名称最后一个汉字/字符（先去掉末尾括号）。
func get_short_label(item_id: String) -> String:
	var name := get_item_name(item_id).strip_edges()
	if name.ends_with("）") or name.ends_with(")"):
		name = name.substr(0, max(0, name.length() - 1)).strip_edges()
	if name.is_empty():
		return "?"
	return name.substr(name.length() - 1, 1)

## 分类色，用于暂时替代物品贴图时的格子底色与顶部色条。
func get_category_color(item_id: String) -> Color:
	var category := String(get_item(item_id).get("category", ""))
	match category:
		"weapon":
			return Color(0.62, 0.26, 0.22)
		"heavy":
			return Color(0.48, 0.44, 0.38)
		"ammo":
			return Color(0.70, 0.56, 0.28)
		"clothing":
			return Color(0.30, 0.40, 0.55)
		"equipment":
			return Color(0.44, 0.42, 0.30)
		"food":
			return Color(0.68, 0.53, 0.30)
		"medical":
			return Color(0.62, 0.65, 0.56)
		"tool":
			return Color(0.50, 0.46, 0.40)
		"material":
			return Color(0.54, 0.49, 0.40)
		"currency":
			return Color(0.78, 0.66, 0.30)
		"document":
			return Color(0.68, 0.63, 0.52)
		_:
			return Color(0.55, 0.50, 0.44)
