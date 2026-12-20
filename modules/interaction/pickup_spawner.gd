extends Node

## 前线前哨固定可拾取物（演示/初始补给）。位置均为世界坐标。
## 后续容器搜刮（L2-3）会替换/扩展这里的初始散落物。

const CAMP_PICKUPS := [
	{ "pos": Vector2(154.0, 246.0), "id": "F01", "count": 1 },
	{ "pos": Vector2(224.0, 176.0), "id": "D05", "count": 5 },
	{ "pos": Vector2(278.0, 132.0), "id": "M01", "count": 2 },
	{ "pos": Vector2(432.0, 690.0), "id": "F02", "count": 2 },
	{ "pos": Vector2(18.0, 288.0), "id": "F21", "count": 1 },
	{ "pos": Vector2(520.0, 680.0), "id": "M02", "count": 1 },
]

func _ready() -> void:
	call_deferred("_spawn_all")

func _spawn_all() -> void:
	var manager := get_tree().get_first_node_in_group("interaction_manager")
	if manager == null or not manager.has_method("spawn_pickup"):
		push_warning("PickupSpawner: 未找到 InteractionManager")
		return
	for entry in CAMP_PICKUPS:
		manager.call("spawn_pickup", String(entry["id"]), int(entry["count"]), Vector2(entry["pos"]), {})
