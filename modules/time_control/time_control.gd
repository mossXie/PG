extends CanvasLayer

## 右上角时间流速控制：暂停 / 正常 / 快进 / 极快。
## 始终处理输入，暂停时按钮仍可点击；调用 TimeManager 切换流速。

var _defs: Array = []
var _buttons: Array = []

func _ready() -> void:
	layer = 20
	process_mode = Node.PROCESS_MODE_ALWAYS
	_defs = [
		{ "text": "暂停", "speed": TimeManager.TimeSpeed.PAUSED },
		{ "text": "正常", "speed": TimeManager.TimeSpeed.NORMAL },
		{ "text": "快进", "speed": TimeManager.TimeSpeed.FAST },
		{ "text": "极快", "speed": TimeManager.TimeSpeed.VERY_FAST },
	]
	var hbox := HBoxContainer.new()
	hbox.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	hbox.offset_left = -222.0
	hbox.offset_top = 8.0
	hbox.offset_right = -10.0
	hbox.offset_bottom = 34.0
	hbox.add_theme_constant_override("separation", 4)
	for def in _defs:
		var btn := Button.new()
		btn.text = def.text
		btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		btn.focus_mode = Control.FOCUS_NONE
		btn.custom_minimum_size = Vector2(46.0, 26.0)
		btn.add_theme_font_size_override("font_size", 12)
		var target_speed: int = def.speed
		btn.pressed.connect(func() -> void: TimeManager.set_time_speed(target_speed))
		hbox.add_child(btn)
		_buttons.append(btn)
	add_child(hbox)
	TimeManager.time_speed_changed.connect(_on_speed_changed)
	_on_speed_changed(TimeManager.time_speed)
	_build_time_jump_buttons()

func _on_speed_changed(speed: int) -> void:
	for i in range(_buttons.size()):
		_buttons[i].disabled = (_defs[i].speed == speed)

## 调试用：屏幕正上方居中，一键跳到 24 点 / 12 点。
func _build_time_jump_buttons() -> void:
	var box := HBoxContainer.new()
	box.set_anchors_preset(Control.PRESET_CENTER_TOP)
	box.offset_left = -80.0
	box.offset_top = 8.0
	box.offset_right = 80.0
	box.offset_bottom = 32.0
	box.add_theme_constant_override("separation", 4)
	var btn_24 := Button.new()
	btn_24.text = "24点"
	btn_24.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_24.focus_mode = Control.FOCUS_NONE
	btn_24.custom_minimum_size = Vector2(56.0, 24.0)
	btn_24.add_theme_font_size_override("font_size", 11)
	btn_24.pressed.connect(func() -> void: _jump_to_hour(24.0))
	box.add_child(btn_24)
	var btn_12 := Button.new()
	btn_12.text = "12点"
	btn_12.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	btn_12.focus_mode = Control.FOCUS_NONE
	btn_12.custom_minimum_size = Vector2(56.0, 24.0)
	btn_12.add_theme_font_size_override("font_size", 11)
	btn_12.pressed.connect(func() -> void: _jump_to_hour(12.0))
	box.add_child(btn_12)
	add_child(box)

func _jump_to_hour(hour: float) -> void:
	var old_day: int = TimeManager.get_day()
	var day_start: float = floorf(TimeManager.elapsed_seconds / GameConstants.SECONDS_PER_GAME_DAY) * GameConstants.SECONDS_PER_GAME_DAY
	TimeManager.elapsed_seconds = day_start + hour * 3600.0
	TimeManager.time_changed.emit()
	if TimeManager.get_day() != old_day:
		EventBus.day_changed.emit(TimeManager.get_day())
