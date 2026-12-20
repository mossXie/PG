extends Control

const SAVE_SELECT_SCENE := "res://modules/save_select/save_select.tscn"
const SETTINGS_SCENE := "res://modules/settings/settings.tscn"
const RANGE_SCENE := "res://modules/world/target_range/target_range.tscn"

@onready var load_button: Button = $MenuButtons/button_load_game
@onready var new_button: Button = $MenuButtons/button_new_game
@onready var tutorial_button: Button = $MenuButtons/button_tutorial
@onready var quit_button: Button = $MenuButtons/button_quit
@onready var settings_button: Button = $MenuButtons/button_settings
@onready var range_button: Button = $MenuButtons/button_range
@onready var tutorial_dialog: AcceptDialog = $TutorialDialog
@onready var quit_dialog: ConfirmationDialog = $QuitDialog

func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	load_button.pressed.connect(_on_load_pressed)
	new_button.pressed.connect(_on_new_pressed)
	tutorial_button.pressed.connect(_on_tutorial_pressed)
	quit_button.pressed.connect(_on_quit_pressed)
	settings_button.pressed.connect(_on_settings_pressed)
	range_button.pressed.connect(_on_range_pressed)
	quit_dialog.confirmed.connect(_on_quit_confirmed)

func _on_load_pressed() -> void:
	SaveManager.current_mode = SaveManager.Mode.LOAD
	SaveManager.selected_slot = -1
	get_tree().change_scene_to_file(SAVE_SELECT_SCENE)

func _on_new_pressed() -> void:
	SaveManager.current_mode = SaveManager.Mode.NEW
	SaveManager.selected_slot = -1
	get_tree().change_scene_to_file(SAVE_SELECT_SCENE)

func _on_settings_pressed() -> void:
	get_tree().change_scene_to_file(SETTINGS_SCENE)

func _on_range_pressed() -> void:
	get_tree().change_scene_to_file(RANGE_SCENE)

func _on_quit_pressed() -> void:
	quit_dialog.popup_centered()

func _on_quit_confirmed() -> void:
	get_tree().quit()

func _on_tutorial_pressed() -> void:
	tutorial_dialog.dialog_text = _build_tutorial_text()
	tutorial_dialog.popup_centered()

func _build_tutorial_text() -> String:
	var lines := PackedStringArray()
	lines.append("移动：上 %s · 下 %s · 左 %s · 右 %s" % [
		SettingsManager.get_bind_text("move_up"),
		SettingsManager.get_bind_text("move_down"),
		SettingsManager.get_bind_text("move_left"),
		SettingsManager.get_bind_text("move_right"),
	])
	lines.append("冲刺：%s　潜行：%s　瞄准：%s" % [
		SettingsManager.get_bind_text("sprint"),
		SettingsManager.get_bind_text("crouch"),
		SettingsManager.get_bind_text("aim"),
	])
	lines.append("角色面板：%s　帮助面板：%s" % [
		SettingsManager.get_bind_text("open_character"),
		SettingsManager.get_bind_text("open_help"),
	])
	lines.append("背包面板：%s　交互 / 拾取：%s　快捷栏：1—5" % [
		SettingsManager.get_bind_text("open_inventory"),
		SettingsManager.get_bind_text("interact"),
	])
	lines.append("暂停 / 返回：Esc　镜头缩放：鼠标滚轮")
	lines.append("枪械：右键瞄准（只在瞄准时显示准心与开火）　左键开火　Q 切换　R 装填")
	lines.append("刺刀：装枪后 F 在射击/刺刀模式间切换，不占副武器槽；手持刺刀时 F 切回主武器")
	lines.append("近战：X 切换劈砍/刺；按住右键格挡，刚举起的短暂窗口可弹反")
	lines.append("瞄准时视锥收窄；白天看远、夜间不延长距离；鼠标到边缘推镜头，松开回中")
	lines.append("恐慌会让近战变慢、变弱、方向偏移；应激爆发进入狂乱（近战攻速提高）")
	lines.append("应激发作、狂乱、酒劲回弹以红色词条显示在左下角状态区")
	lines.append("疲劳、应激、恐慌会放慢装填并影响精度；恐慌高且敌人在 15m 内会中断装填（进度保留）")
	lines.append("主菜单可进入靶场：练习靶 10/20/34/50/80m，敌军标记靶约 13m")
	lines.append("背包里右键冷兵器：手持（近战）；刺刀还可装到主武器上。")
	lines.append("调试信息：F3　切换携带光源：L（调试占位）")
	lines.append("按键可在“设置 → 控制”中重新绑定。")
	lines.append("")
	lines.append("在腐疫笼罩的战场上寻找资源、控制光源，尽量生存下去。")
	return "\n".join(lines)
