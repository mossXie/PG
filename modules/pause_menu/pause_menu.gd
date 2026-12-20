extends CanvasLayer

## 游戏内暂停菜单：Esc 切换，暂停时冻结游戏；提供继续/保存/读取/设置/返回主菜单/离开。

const SAVE_SELECT_SCENE := "res://modules/save_select/save_select.tscn"
const SETTINGS_SCENE := "res://modules/settings/settings.tscn"
const MAIN_MENU_SCENE := "res://modules/main_menu/main_menu.tscn"

@onready var continue_button: Button = $CenterContainer/MenuBox/ContinueButton
@onready var save_button: Button = $CenterContainer/MenuBox/SaveButton
@onready var load_button: Button = $CenterContainer/MenuBox/LoadButton
@onready var settings_button: Button = $CenterContainer/MenuBox/SettingsButton
@onready var return_menu_button: Button = $CenterContainer/MenuBox/ReturnMenuButton
@onready var quit_button: Button = $CenterContainer/MenuBox/QuitButton
@onready var return_menu_dialog: ConfirmationDialog = $ReturnMenuDialog
@onready var quit_dialog: ConfirmationDialog = $QuitDialog

func _ready() -> void:
	continue_button.pressed.connect(close_menu)
	save_button.pressed.connect(_on_save)
	load_button.pressed.connect(_on_load)
	settings_button.pressed.connect(_on_settings)
	return_menu_button.pressed.connect(_on_return_menu_pressed)
	quit_button.pressed.connect(_on_quit_pressed)
	return_menu_dialog.confirmed.connect(_on_return_menu_confirmed)
	quit_dialog.confirmed.connect(_on_quit_confirmed)
	if SaveManager.reopen_pause_menu:
		# 从子界面返回：重新打开暂停菜单并保持暂停
		SaveManager.reopen_pause_menu = false
		open_menu()
	else:
		close_menu()

func _input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		var hud := get_tree().get_first_node_in_group("hud")
		if hud != null and hud.has_method("consume_escape") and hud.call("consume_escape"):
			return
		toggle_menu()

func toggle_menu() -> void:
	if visible:
		close_menu()
	else:
		open_menu()

func open_menu() -> void:
	visible = true
	get_tree().paused = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE

func close_menu() -> void:
	visible = false
	# 若玩家把时间流速停在“暂停”，关闭暂停菜单后仍保持时间冻结
	get_tree().paused = TimeManager.time_speed == TimeManager.TimeSpeed.PAUSED

func _on_save() -> void:
	_leave_to_save_ui(SaveManager.Mode.SAVE)

func _on_load() -> void:
	_leave_to_save_ui(SaveManager.Mode.LOAD)

func _leave_to_save_ui(mode: int) -> void:
	# 离开当前世界进入存档界面：解除暂停、标记来源、设置模式
	_resume_time_if_paused()
	get_tree().paused = false
	SaveManager.in_game_context = true
	SaveManager.current_mode = mode
	SaveManager.selected_slot = -1
	get_tree().change_scene_to_file(SAVE_SELECT_SCENE)

func _on_settings() -> void:
	_resume_time_if_paused()
	get_tree().paused = false
	SaveManager.in_game_context = true
	get_tree().change_scene_to_file(SETTINGS_SCENE)

func _on_return_menu_pressed() -> void:
	return_menu_dialog.popup_centered()

func _on_quit_pressed() -> void:
	quit_dialog.popup_centered()

func _on_return_menu_confirmed() -> void:
	_resume_time_if_paused()
	get_tree().paused = false
	SaveManager.in_game_context = false
	SaveManager.selected_slot = -1
	get_tree().change_scene_to_file(MAIN_MENU_SCENE)

func _on_quit_confirmed() -> void:
	get_tree().paused = false
	get_tree().quit()

## 手动时间“暂停”时离开世界：恢复时间流速，避免菜单场景里时间倍率停在 PAUSED。
func _resume_time_if_paused() -> void:
	if TimeManager.time_speed == TimeManager.TimeSpeed.PAUSED:
		TimeManager.set_time_speed(TimeManager.TimeSpeed.NORMAL)
