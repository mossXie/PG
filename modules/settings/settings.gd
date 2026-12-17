extends Control

const MAIN_MENU_SCENE := "res://modules/main_menu/main_menu.tscn"
const WORLD_SCENE := "res://modules/world/world.tscn"

@onready var mode_option: OptionButton = $MainLayout/SettingsBox/ModeRow/ModeOption
@onready var resolution_option: OptionButton = $MainLayout/SettingsBox/ResolutionRow/ResolutionOption
@onready var vsync_option: OptionButton = $MainLayout/SettingsBox/VsyncRow/VsyncOption
@onready var fps_option: OptionButton = $MainLayout/SettingsBox/FpsRow/FpsOption
@onready var back_button: Button = $MainLayout/BottomButtons/BackButton
@onready var reset_button: Button = $MainLayout/BottomButtons/ResetButton

# 帧率上限选项（显示名, 实际值；0 表示无限制）
const FPS_CHOICES := [
	{"label": "30", "value": 30},
	{"label": "60", "value": 60},
	{"label": "120", "value": 120},
	{"label": "144", "value": 144},
	{"label": "165", "value": 165},
	{"label": "无限制", "value": 0},
]

func _ready() -> void:
	_build_mode_options()
	_build_resolution_options()
	_build_vsync_options()
	_build_fps_options()
	# 先根据当前设置选中，再连接信号，避免初始化时误触发
	_sync_selections()
	mode_option.item_selected.connect(_on_mode_selected)
	resolution_option.item_selected.connect(_on_resolution_selected)
	vsync_option.item_selected.connect(_on_vsync_selected)
	fps_option.item_selected.connect(_on_fps_selected)
	back_button.pressed.connect(_on_back)
	reset_button.pressed.connect(_on_reset)

func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		_on_back()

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

func _on_reset() -> void:
	SettingsManager.reset_to_default()
	# 默认分辨率可能需要重新出现在列表中，重建后再同步所有选中项
	_build_resolution_options()
	_sync_selections()

func _on_back() -> void:
	var back_to_game := SaveManager.in_game_context
	SaveManager.in_game_context = false
	if back_to_game:
		# 从暂停菜单进入设置：返回暂停菜单
		SaveManager.reopen_pause_menu = true
		get_tree().change_scene_to_file(WORLD_SCENE)
	else:
		# 从主菜单进入设置：返回主菜单
		get_tree().change_scene_to_file(MAIN_MENU_SCENE)
