extends CanvasLayer

## 右上角时间流速控制：暂停 / 正常 / 快进 / 极快。
## 始终处理输入，暂停时按钮仍可点击；调用 TimeManager 切换流速。

var _defs: Array = []
var _buttons: Array = []

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_defs = [
		{ "text": "暂停", "speed": TimeManager.TimeSpeed.PAUSED },
		{ "text": "正常", "speed": TimeManager.TimeSpeed.NORMAL },
		{ "text": "快进", "speed": TimeManager.TimeSpeed.FAST },
		{ "text": "极快", "speed": TimeManager.TimeSpeed.VERY_FAST },
	]
	var hbox := HBoxContainer.new()
	hbox.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	hbox.offset_left = -360.0
	hbox.offset_top = 12.0
	hbox.offset_right = -12.0
	hbox.offset_bottom = 52.0
	hbox.add_theme_constant_override("separation", 6)
	for def in _defs:
		var btn := Button.new()
		btn.text = def.text
		btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var target_speed: int = def.speed
		btn.pressed.connect(func() -> void: TimeManager.set_time_speed(target_speed))
		hbox.add_child(btn)
		_buttons.append(btn)
	add_child(hbox)
	TimeManager.time_speed_changed.connect(_on_speed_changed)
	_on_speed_changed(TimeManager.time_speed)

func _on_speed_changed(speed: int) -> void:
	for i in range(_buttons.size()):
		_buttons[i].disabled = (_defs[i].speed == speed)
