extends Node2D

## 测试世界控制：调试信息显示（F3 切换）。
## 昼夜 CanvasModulate 与太阳光照由 SunSystem 统一驱动。
## 新地图的默认相机构图由本场景设置：3/4 俯视下拉远并略微上移视线，
## 让玩家在前哨庭院能同时看清农舍立面、营火与帐篷（滚轮仍可自由缩放）。

const SCENE_CAMERA_ZOOM := 0.70
const SCENE_CAMERA_OFFSET := Vector2(0.0, -80.0)
const TARGET_DUMMY := preload("res://modules/combat/target_dummy.gd")

@onready var debug_label: Label = $DebugLayer/DebugLabel

var debug_visible := false

func _ready() -> void:
	debug_label.visible = false
	var cam := $Player.get_node_or_null("Camera2D") as Camera2D
	if cam != null:
		cam.zoom = Vector2(SCENE_CAMERA_ZOOM, SCENE_CAMERA_ZOOM)
		cam.position = SCENE_CAMERA_OFFSET
	_spawn_target_dummies()

func _spawn_target_dummies() -> void:
	# 营地右侧空地上的练习靶（调试/验证枪械和刺刀用）。
	for pos in [Vector2(430.0, 260.0), Vector2(530.0, 360.0)]:
		var dummy = TARGET_DUMMY.new()
		dummy.name = "TargetDummy"
		dummy.position = pos
		add_child(dummy)

func _input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and event.keycode == KEY_F3:
		debug_visible = not debug_visible
		debug_label.visible = debug_visible

func _process(_delta: float) -> void:
	if debug_visible:
		debug_label.text = _debug_text()

func _debug_text() -> String:
	var state := "睡眠中" if TimeManager.is_sleeping() else "清醒"
	var light_text := "有" if $Player.has_light else "无"
	return "第 %d 天  %s\n饱腹：%.0f  水分：%.0f  疲劳：%.0f\n生命：%.0f  流血：%.0f  疼痛：%.0f\n腐疫：%.0f  应激：%.0f  恐慌：%.0f\n光源：%s（L 切换）\n状态：%s\n（按 F3 关闭）" % [
		TimeManager.get_day(),
		TimeManager.get_time_string(),
		BodyManager.satiety,
		BodyManager.hydration,
		BodyManager.fatigue,
		BodyManager.hp,
		BodyManager.bleeding,
		BodyManager.pain,
		BodyManager.plague,
		BodyManager.stress_load,
		BodyManager.panic,
		light_text,
		state,
	]
