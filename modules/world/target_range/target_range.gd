extends Node2D

## 靶场入口：重置角色/背包到测试基线，补充几种冷兵器与定装弹，调整到正午、相机缩放。
## 这是独立的验收地图，不写入存档；返回主菜单即可离开。

const TARGET_RANGE_CAMERA_ZOOM := 0.72
const RANGE_TEST_ITEMS := ["C07", "C19", "C34", "C30"]

func _ready() -> void:
	# 先完成测试基线，再让 Player 在下一帧刷新武器状态。
	BodyManager.reset_to_initial()
	InventoryManager.reset_to_initial()
	TimeManager.reset_to_initial()
	TimeManager.set_time_speed(TimeManager.TimeSpeed.NORMAL)
	TimeManager.elapsed_seconds = 12.0 * 3600.0
	TimeManager.time_changed.emit()
	for item_id in RANGE_TEST_ITEMS:
		InventoryManager.add_item(item_id, 1, {}, false)
	InventoryManager.add_item("D05", 20, {}, false)
	var cam := $Player.get_node_or_null("Camera2D") as Camera2D
	if cam != null:
		cam.zoom = Vector2(TARGET_RANGE_CAMERA_ZOOM, TARGET_RANGE_CAMERA_ZOOM)
	EventBus.hud_message.emit("靶场：练习靶 10—80m\n敌军标记靶 13m。", "info")
