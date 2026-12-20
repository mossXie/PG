extends Node2D

## 地面可拾取物：按 E 拾取到背包。使用简单手绘袋状图标，不依赖物品贴图资源。

var item_id: String = ""
var count: int = 1
var meta: Dictionary = {}
var interaction_radius: float = 72.0
var _highlighted: bool = false
var _pulse: float = 0.0

func _ready() -> void:
	add_to_group("interactable")
	visibility_layer = 4
	z_index = int(global_position.y)
	queue_redraw()

func setup(id: String, amount: int, item_meta: Dictionary = {}) -> void:
	item_id = id
	count = max(1, amount)
	meta = item_meta.duplicate(true)
	queue_redraw()

func _process(delta: float) -> void:
	_pulse += delta
	z_index = int(global_position.y)
	if _highlighted:
		queue_redraw()

func set_highlighted(value: bool) -> void:
	if _highlighted == value:
		return
	_highlighted = value
	queue_redraw()

func get_hold_time() -> float:
	return 0.0

func is_available(_player: Node) -> bool:
	return count > 0 and ItemDB.has_item(item_id)

func get_interaction_prompt(_player: Node) -> String:
	return "[%s] 拾取 %s ×%d" % [
		SettingsManager.get_bind_text("interact"),
		ItemDB.get_item_name(item_id),
		count,
	]

func interact(_player: Node) -> void:
	if count <= 0 or not ItemDB.has_item(item_id):
		return
	var added: int = InventoryManager.add_item(item_id, count, meta, false)
	if added <= 0:
		EventBus.hud_message.emit("背包已满，无法拾取：%s" % ItemDB.get_item_name(item_id), "warning")
		return
	EventBus.hud_message.emit("拾取：%s ×%d" % [ItemDB.get_item_name(item_id), added], "success")
	count -= added
	if count <= 0:
		queue_free()
	else:
		queue_redraw()

func _category_tint() -> Color:
	var data := ItemDB.get_item(item_id)
	match String(data.get("category", "")):
		"food":
			return Color(0.69, 0.54, 0.35, 1.0)
		"medical":
			return Color(0.76, 0.74, 0.65, 1.0)
		"ammo":
			return Color(0.70, 0.57, 0.28, 1.0)
		"weapon":
			return Color(0.46, 0.48, 0.50, 1.0)
		"material", "tool":
			return Color(0.54, 0.48, 0.38, 1.0)
		_:
			return Color(0.62, 0.53, 0.40, 1.0)

func _draw() -> void:
	# 地面阴影
	draw_circle(Vector2(0.0, 0.0), 13.0, Color(0.0, 0.0, 0.0, 0.38))
	# 袋身
	var tint := _category_tint()
	var outline := Color(0.12, 0.10, 0.08, 0.95)
	var body := PackedVector2Array([
		Vector2(-12.0, -2.0), Vector2(-14.0, -17.0), Vector2(-8.0, -25.0),
		Vector2(8.0, -25.0), Vector2(14.0, -17.0), Vector2(12.0, -2.0),
	])
	draw_colored_polygon(body, tint)
	draw_polyline(PackedVector2Array([
		Vector2(-12.0, -2.0), Vector2(-14.0, -17.0), Vector2(-8.0, -25.0),
		Vector2(8.0, -25.0), Vector2(14.0, -17.0), Vector2(12.0, -2.0),
		Vector2(-12.0, -2.0),
	]), outline, 1.4)
	# 袋口与束绳
	draw_rect(Rect2(-7.0, -29.0, 14.0, 5.0), tint.darkened(0.25))
	draw_line(Vector2(-7.0, -24.0), Vector2(7.0, -24.0), outline, 1.5)
	# 袋面小标记（提示可拾取）
	draw_rect(Rect2(-3.0, -17.0, 6.0, 7.0), Color(0.90, 0.82, 0.62, 0.85))
	if _highlighted:
		var glow: float = 0.55 + 0.35 * sin(_pulse * 6.0)
		draw_arc(Vector2(0.0, -11.0), 24.0, -2.5, 0.65, 18, Color(0.95, 0.82, 0.45, glow), 1.6)
