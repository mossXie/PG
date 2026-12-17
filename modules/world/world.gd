extends Node2D

## 测试世界控制：调试信息显示（F3 切换）。
## 昼夜 CanvasModulate 与太阳光照由 SunSystem 统一驱动。

@onready var debug_label: Label = $DebugLayer/DebugLabel

var debug_visible := false

func _ready() -> void:
	debug_label.visible = false

func _input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and event.keycode == KEY_F3:
		debug_visible = not debug_visible
		debug_label.visible = debug_visible

func _process(_delta: float) -> void:
	if debug_visible:
		debug_label.text = _debug_text()

func _debug_text() -> String:
	var state := "睡眠中" if TimeManager.is_sleeping() else "清醒"
	return "第 %d 天  %s\n疲劳：%.1f\n状态：%s\n（按 F3 关闭）" % [
		TimeManager.get_day(),
		TimeManager.get_time_string(),
		TimeManager.fatigue,
		state,
	]
