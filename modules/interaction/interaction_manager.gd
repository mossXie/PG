extends Node

## 场景交互管理器：扫描玩家附近的可交互节点，显示提示、处理按键与长按进度。
## 可交互节点加入 "interactable" 组并实现：
##   is_available(player) / get_interaction_prompt(player) / get_hold_time() / interact(player)
## 可选实现 set_highlighted(bool)。

const INTERACTABLE_GROUP := "interactable"
const SCAN_INTERVAL := 0.08
const DROP_OFFSET_MIN := 38.0
const DROP_OFFSET_MAX := 56.0

var player: Node2D = null
var current_target: Node = null
var _scan_accum: float = 0.0
var _hold_elapsed: float = 0.0
var _hold_target: Node = null
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()

func _ready() -> void:
	add_to_group("interaction_manager")
	_rng.randomize()
	InventoryManager.item_dropped.connect(_on_item_dropped)

func _process(delta: float) -> void:
	if player == null or not is_instance_valid(player):
		player = _find_player()
		if player == null:
			return
	_scan_accum += delta
	if _scan_accum >= SCAN_INTERVAL:
		_scan_accum = 0.0
		_update_target()
	_update_hold(delta)

func _find_player() -> Node2D:
	var node := get_tree().get_first_node_in_group("player")
	return node as Node2D

func _update_target() -> void:
	var best: Node = null
	var best_dist := INF
	var origin: Vector2 = player.global_position
	for node in get_tree().get_nodes_in_group(INTERACTABLE_GROUP):
		if not is_instance_valid(node) or not node.has_method("is_available"):
			continue
		if not bool(node.call("is_available", player)):
			continue
		var node2d := node as Node2D
		if node2d == null:
			continue
		var radius: float = 72.0
		if node.get("interaction_radius") != null:
			radius = float(node.get("interaction_radius"))
		var dist: float = origin.distance_to(node2d.global_position)
		if dist <= radius and dist < best_dist:
			best = node
			best_dist = dist
	if best != current_target:
		if current_target != null and is_instance_valid(current_target) and current_target.has_method("set_highlighted"):
			current_target.call("set_highlighted", false)
		current_target = best
		_hold_elapsed = 0.0
		_hold_target = null
		if current_target != null and current_target.has_method("set_highlighted"):
			current_target.call("set_highlighted", true)

func _update_hold(delta: float) -> void:
	if current_target == null:
		_hold_elapsed = 0.0
		_hold_target = null
		return
	if current_target != _hold_target:
		_hold_target = current_target
		_hold_elapsed = 0.0
	var hold_time: float = float(current_target.call("get_hold_time")) if current_target.has_method("get_hold_time") else 0.0
	if hold_time <= 0.0:
		_hold_elapsed = 0.0
		return
	if not Input.is_action_pressed("interact"):
		_hold_elapsed = 0.0
		return
	_hold_elapsed += delta
	if _hold_elapsed >= hold_time:
		_hold_elapsed = 0.0
		current_target.call("interact", player)
		_update_target()

func _unhandled_input(event: InputEvent) -> void:
	if not event.is_action_pressed("interact"):
		return
	if current_target == null or not is_instance_valid(current_target):
		return
	var hold_time: float = float(current_target.call("get_hold_time")) if current_target.has_method("get_hold_time") else 0.0
	if hold_time > 0.0:
		return
	get_viewport().set_input_as_handled()
	current_target.call("interact", player)
	_update_target()

func get_current_target() -> Node:
	return current_target

func get_prompt_text() -> String:
	if current_target == null or not is_instance_valid(current_target):
		return ""
	if current_target.has_method("get_interaction_prompt"):
		return String(current_target.call("get_interaction_prompt", player))
	return ""

func get_hold_time() -> float:
	if current_target == null or not is_instance_valid(current_target):
		return 0.0
	if current_target.has_method("get_hold_time"):
		return float(current_target.call("get_hold_time"))
	return 0.0

func get_hold_progress() -> float:
	var hold_time := get_hold_time()
	if hold_time <= 0.0:
		return 0.0
	return clampf(_hold_elapsed / hold_time, 0.0, 1.0)

func spawn_pickup(item_id: String, count: int, pos: Vector2, meta: Dictionary = {}) -> Node:
	if not ItemDB.has_item(item_id) or count <= 0:
		return null
	var scene: PackedScene = load("res://modules/interaction/pickup_item.tscn")
	if scene == null:
		push_error("InteractionManager: 无法加载 pickup_item.tscn")
		return null
	var pickup: Node2D = scene.instantiate()
	pickup.call("setup", item_id, count, meta)
	pickup.position = pos
	get_parent().add_child(pickup)
	return pickup

func _on_item_dropped(item_id: String, count: int, slot: Dictionary) -> void:
	if player == null or not is_instance_valid(player):
		player = _find_player()
	if player == null:
		return
	var angle: float = _rng.randf_range(0.0, TAU)
	var offset: float = _rng.randf_range(DROP_OFFSET_MIN, DROP_OFFSET_MAX)
	var drop_pos: Vector2 = player.global_position + Vector2.from_angle(angle) * offset
	var meta := {}
	if slot.has("portions"):
		meta["portions"] = int(slot["portions"])
	if slot.has("freshness_seconds"):
		meta["freshness_seconds"] = float(slot["freshness_seconds"])
	if slot.has("durability"):
		meta["durability"] = float(slot["durability"])
	spawn_pickup(item_id, count, drop_pos, meta)
