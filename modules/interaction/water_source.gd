extends Node2D

## 水源交互点（前哨水井）：长按交互键把水壶打满。
## 交互文本与按键实时读取 SettingsManager / InventoryManager。

var interaction_radius: float = 118.0

func _ready() -> void:
	add_to_group("interactable")
	z_index = int(global_position.y)

func is_available(_player: Node) -> bool:
	return true

func get_hold_time() -> float:
	if not InventoryManager.has_inventory_item("U46"):
		return 0.0
	var data := ItemDB.get_item("U46")
	var capacity: int = int(data.get("container_capacity", 3))
	return 1.2 if InventoryManager.get_water_flask_portions() < capacity else 0.0

func get_interaction_prompt(_player: Node) -> String:
	var key: String = SettingsManager.get_bind_text("interact")
	if not InventoryManager.has_inventory_item("U46"):
		return "[%s] 水源（需要水壶）" % key
	var data := ItemDB.get_item("U46")
	var capacity: int = int(data.get("container_capacity", 3))
	var portions: int = InventoryManager.get_water_flask_portions()
	if portions >= capacity:
		return "水壶已满（%d/%d）" % [portions, capacity]
	return "[长按 %s] 打满水壶（%d/%d）" % [key, portions, capacity]

func interact(_player: Node) -> void:
	if not InventoryManager.has_inventory_item("U46"):
		EventBus.hud_message.emit("需要先有一把水壶才能打水。", "warning")
		return
	var added: int = InventoryManager.refill_water_flask()
	if added > 0:
		var data := ItemDB.get_item("U46")
		EventBus.hud_message.emit("水壶已打满（%d/%d）。" % [InventoryManager.get_water_flask_portions(), int(data.get("container_capacity", 3))], "success")
	elif added == 0:
		EventBus.hud_message.emit("水壶已经满了。", "info")
