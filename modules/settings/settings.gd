extends Control

const MAIN_MENU_SCENE := "res://modules/main_menu/main_menu.tscn"
const WORLD_SCENE := "res://modules/world/world.tscn"

@onready var mode_option: OptionButton = $MainLayout/SettingsBox/ModeRow/ModeOption
@onready var resolution_option: OptionButton = $MainLayout/SettingsBox/ResolutionRow/ResolutionOption
@onready var vsync_option: OptionButton = $MainLayout/SettingsBox/VsyncRow/VsyncOption
@onready var fps_option: OptionButton = $MainLayout/SettingsBox/FpsRow/FpsOption
@onready var grain_option: OptionButton = $MainLayout/SettingsBox/GrainRow/GrainOption
@onready var back_button: Button = $MainLayout/BottomButtons/BackButton
@onready var reset_button: Button = $MainLayout/BottomButtons/ResetButton
@onready var display_tab_button: Button = $MainLayout/Tabs/DisplayTabButton
@onready var controls_tab_button: Button = $MainLayout/Tabs/ControlsTabButton
@onready var settings_box: VBoxContainer = $MainLayout/SettingsBox
@onready var controls_page: VBoxContainer = $MainLayout/ControlsPage
@onready var controls_list: VBoxContainer = $MainLayout/ControlsPage/ControlsScroll/ControlsList
@onready var controls_status: Label = $MainLayout/ControlsPage/ControlsStatus
@onready var reset_keys_button: Button = $MainLayout/ControlsPage/ResetKeysButton

# 帧率上限选项（显示名, 实际值；0 表示无限制）
const FPS_CHOICES := [
	{"label": "30", "value": 30},
	{"label": "60", "value": 60},
	{"label": "120", "value": 120},
	{"label": "144", "value": 144},
	{"label": "165", "value": 165},
	{"label": "无限制", "value": 0},
]

var _key_buttons: Dictionary = {}
var _listening_action := ""
var _listening_button: Button = null

func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_build_mode_options()
	_build_resolution_options()
	_build_vsync_options()
	_build_fps_options()
	_build_grain_options()
	# 先根据当前设置选中，再连接信号，避免初始化时误触发
	_sync_selections()
	mode_option.item_selected.connect(_on_mode_selected)
	resolution_option.item_selected.connect(_on_resolution_selected)
	vsync_option.item_selected.connect(_on_vsync_selected)
	fps_option.item_selected.connect(_on_fps_selected)
	grain_option.item_selected.connect(_on_grain_selected)
	back_button.pressed.connect(_on_back)
	reset_button.pressed.connect(_on_reset)
	display_tab_button.pressed.connect(_select_page.bind(0))
	controls_tab_button.pressed.connect(_select_page.bind(1))
	reset_keys_button.pressed.connect(_on_reset_keys_pressed)
	display_tab_button.focus_mode = Control.FOCUS_NONE
	controls_tab_button.focus_mode = Control.FOCUS_NONE
	_build_control_rows()
	_select_page(0)

func _input(event: InputEvent) -> void:
	if _listening_action == "":
		return
	if event is InputEventKey and event.pressed and not event.echo:
		get_viewport().set_input_as_handled()
		var key: int = event.physical_keycode
		if key == 0:
			key = event.keycode
		if key == KEY_ESCAPE:
			_stop_listening()
			controls_status.text = "已取消。"
			return
		_apply_bind({ "type": "key", "physical": key })
	elif event is InputEventMouseButton and event.pressed:
		var button: int = event.button_index
		if button == MOUSE_BUTTON_LEFT or button == MOUSE_BUTTON_WHEEL_UP or button == MOUSE_BUTTON_WHEEL_DOWN:
			return
		get_viewport().set_input_as_handled()
		_apply_bind({ "type": "mouse", "button": button })

func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		_on_back()

# ---- 分页 ----
func _select_page(index: int) -> void:
	_stop_listening()
	settings_box.visible = index == 0
	controls_page.visible = index == 1
	_update_tab_style(display_tab_button, index == 0)
	_update_tab_style(controls_tab_button, index == 1)
	if index == 1:
		_refresh_bind_buttons()
		controls_status.text = "点击键位按钮后按下新按键；Esc 取消。"
	else:
		controls_status.text = ""

func _update_tab_style(button: Button, active: bool) -> void:
	var color := Color(0.95, 0.85, 0.65) if active else Color(0.62, 0.58, 0.5)
	button.add_theme_color_override("font_color", color)
	button.add_theme_color_override("font_hover_color", Color(0.95, 0.85, 0.65))
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.0, 0.0, 0.0, 0.0)
	style.content_margin_left = 12.0
	style.content_margin_right = 12.0
	style.content_margin_top = 2.0
	style.content_margin_bottom = 4.0
	style.border_color = Color(0.8, 0.66, 0.4, 0.95)
	style.border_width_bottom = 2 if active else 0
	button.add_theme_stylebox_override("normal", style)
	button.add_theme_stylebox_override("hover", style)
	button.add_theme_stylebox_override("pressed", style)
	button.add_theme_stylebox_override("focus", StyleBoxEmpty.new())

# ---- 键位控制页 ----
func _build_control_rows() -> void:
	for child in controls_list.get_children():
		child.queue_free()
	_key_buttons.clear()
	for entry in SettingsManager.BIND_ACTIONS:
		var action: String = entry["action"]
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 12)
		var label := Label.new()
		label.text = String(entry["label"])
		label.custom_minimum_size = Vector2(200.0, 0.0)
		label.add_theme_font_size_override("font_size", 15)
		row.add_child(label)
		var spacer := Control.new()
		spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(spacer)
		var button := Button.new()
		button.custom_minimum_size = Vector2(220.0, 0.0)
		button.focus_mode = Control.FOCUS_NONE
		button.add_theme_font_size_override("font_size", 16)
		button.text = SettingsManager.get_bind_text(action)
		button.pressed.connect(_on_bind_pressed.bind(action, button))
		row.add_child(button)
		controls_list.add_child(row)
		_key_buttons[action] = button
	_refresh_bind_buttons()

func _refresh_bind_buttons() -> void:
	for action in _key_buttons.keys():
		var button: Button = _key_buttons[action]
		if button != _listening_button:
			button.text = SettingsManager.get_bind_text(action)

func _on_bind_pressed(action: String, button: Button) -> void:
	if _listening_action != "":
		_stop_listening()
	_listening_action = action
	_listening_button = button
	button.text = "按下新按键…"
	controls_status.text = "请按下新的按键（Esc 取消；鼠标右键/中键可绑定）。"

func _apply_bind(desc: Dictionary) -> void:
	var action: String = _listening_action
	var conflict: String = SettingsManager.find_conflict(action, desc)
	if conflict != "":
		controls_status.text = "该键已被「%s」占用，请换一个。" % conflict
		return
	SettingsManager.set_keybind_event(action, desc)
	_stop_listening()
	_refresh_bind_buttons()
	controls_status.text = "已保存。"
	# 设置改变也可能影响 HUD 的提示文本；设置界面在独立场景中，无需额外处理

func _stop_listening() -> void:
	if _listening_button != null and _listening_action != "":
		_listening_button.text = SettingsManager.get_bind_text(_listening_action)
	_listening_action = ""
	_listening_button = null

func _on_reset_keys_pressed() -> void:
	_stop_listening()
	SettingsManager.reset_keybinds()
	_refresh_bind_buttons()
	controls_status.text = "已恢复默认按键。"

# ---- 构建下拉项 ----
func _build_mode_options() -> void:
	mode_option.clear()
	_add_meta_item(mode_option, "窗口化", DisplayServer.WINDOW_MODE_WINDOWED)
	_add_meta_item(mode_option, "全屏（无边框）", DisplayServer.WINDOW_MODE_FULLSCREEN)
	_add_meta_item(mode_option, "独占全屏", DisplayServer.WINDOW_MODE_EXCLUSIVE_FULLSCREEN)

func _build_resolution_options() -> void:
	resolution_option.clear()
	for res in SettingsManager.get_available_resolutions():
		_add_meta_item(resolution_option, _resolution_label(res), res)

func _resolution_label(res: Vector2i) -> String:
	var label := "%d × %d" % [res.x, res.y]
	if res == Vector2i(2560, 1440):
		label += "（2K）"
	elif res == Vector2i(3840, 2160):
		label += "（4K）"
	return label

func _build_vsync_options() -> void:
	vsync_option.clear()
	_add_meta_item(vsync_option, "开", DisplayServer.VSYNC_ENABLED)
	_add_meta_item(vsync_option, "关", DisplayServer.VSYNC_DISABLED)

func _build_fps_options() -> void:
	fps_option.clear()
	for choice in FPS_CHOICES:
		_add_meta_item(fps_option, choice.label, choice.value)

func _build_grain_options() -> void:
	grain_option.clear()
	_add_meta_item(grain_option, "开", true)
	_add_meta_item(grain_option, "关", false)

func _add_meta_item(option: OptionButton, label: String, value) -> void:
	var idx := option.item_count
	option.add_item(label)
	option.set_item_metadata(idx, value)

# ---- 根据当前设置选中对应项 ----
func _sync_selections() -> void:
	_select_by_meta(mode_option, SettingsManager.window_mode)
	_select_by_meta(resolution_option, SettingsManager.resolution)
	_select_by_meta(vsync_option, SettingsManager.vsync_mode)
	_select_by_meta(fps_option, SettingsManager.max_fps)
	_select_by_meta(grain_option, SettingsManager.film_grain_enabled)

func _select_by_meta(option: OptionButton, value) -> void:
	for i in option.item_count:
		if option.get_item_metadata(i) == value:
			option.select(i)
			return

# ---- 信号处理：即时生效 ----
func _on_mode_selected(_index: int) -> void:
	SettingsManager.set_window_mode(mode_option.get_selected_metadata())

func _on_resolution_selected(_index: int) -> void:
	SettingsManager.set_resolution(resolution_option.get_selected_metadata())

func _on_vsync_selected(_index: int) -> void:
	SettingsManager.set_vsync(vsync_option.get_selected_metadata())

func _on_fps_selected(_index: int) -> void:
	SettingsManager.set_max_fps(fps_option.get_selected_metadata())

func _on_grain_selected(_index: int) -> void:
	SettingsManager.set_film_grain(grain_option.get_selected_metadata())

func _on_reset() -> void:
	_stop_listening()
	SettingsManager.reset_to_default()
	# 默认分辨率可能需要重新出现在列表中，重建后再同步所有选中项
	_build_resolution_options()
	_sync_selections()
	_refresh_bind_buttons()
	controls_status.text = "已恢复默认设置与默认按键。"

func _on_back() -> void:
	_stop_listening()
	var back_to_game := SaveManager.in_game_context
	SaveManager.in_game_context = false
	if back_to_game:
		# 从暂停菜单进入设置：返回暂停菜单
		SaveManager.reopen_pause_menu = true
		get_tree().change_scene_to_file(WORLD_SCENE)
	else:
		# 从主菜单进入设置：返回主菜单
		get_tree().change_scene_to_file(MAIN_MENU_SCENE)
