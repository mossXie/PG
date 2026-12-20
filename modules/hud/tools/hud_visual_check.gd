extends Node

## HUD / 菜单 / 字体 自动截图验收（开发期工具）。
## 用法：临时把 project.godot 的 run/main_scene 指向本场景，非 headless 运行；
## 跑完把 main_scene 改回 res://modules/main_menu/main_menu.tscn。

const WORLD_SCENE := "res://modules/world/world.tscn"
const OUT_DIR := "C:/Users/Administrator/Desktop/神罚瘟疫/visual_check/hud/"

var _world: Node
var _hud: Node
var _pause_menu: Node

func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(OUT_DIR)
	get_tree().create_timer(150.0).timeout.connect(func() -> void:
		push_error("HUD_CHECK_TIMEOUT")
		get_tree().quit(2))
	get_window().size = Vector2i(1280, 720)
	await _frames(3)

	# 主菜单字体
	var menu: Node = load("res://modules/main_menu/main_menu.tscn").instantiate()
	add_child(menu)
	await _frames(10)
	await _shot("00_main_menu")
	await _seconds(2.5)
	print("HUD_CHECK_MENU_FPS=", Engine.get_frames_per_second())
	await _shot("00b_main_menu_later")
	print("HUD_CHECK_RANGE_BUTTON=", menu.get_node_or_null("MenuButtons/button_range") != null)
	var tutorial_btn: Button = menu.get_node("MenuButtons/button_tutorial")
	tutorial_btn.emit_signal("pressed")
	await _frames(8)
	await _shot("00c_tutorial")
	menu.get_node("TutorialDialog").hide()
	await _frames(3)
	menu.queue_free()
	await _frames(3)

	# 设置：显示 / 控制
	var settings: Node = load("res://modules/settings/settings.tscn").instantiate()
	add_child(settings)
	await _frames(6)
	await _shot("01_settings_display")
	settings.call("_select_page", 1)
	await _frames(4)
	await _shot("02_settings_controls")

	# 键位重绑定：点击键位按钮 → 按下 K → 冲突检测 → 恢复默认
	var key_buttons: Dictionary = settings.get("_key_buttons")
	var char_btn: Button = key_buttons["open_character"]
	char_btn.emit_signal("pressed")
	var key_event := InputEventKey.new()
	key_event.physical_keycode = KEY_K
	key_event.pressed = true
	settings.call("_input", key_event)
	await _frames(2)
	print("HUD_CHECK_REBIND=", SettingsManager.get_bind_text("open_character"))
	var help_btn: Button = key_buttons["open_help"]
	help_btn.emit_signal("pressed")
	var conflict_event := InputEventKey.new()
	conflict_event.physical_keycode = KEY_K
	conflict_event.pressed = true
	settings.call("_input", conflict_event)
	await _frames(2)
	print("HUD_CHECK_CONFLICT_STATUS=", settings.get_node("MainLayout/ControlsPage/ControlsStatus").text)
	var cancel_event := InputEventKey.new()
	cancel_event.physical_keycode = KEY_ESCAPE
	cancel_event.pressed = true
	settings.call("_input", cancel_event)
	settings.get_node("MainLayout/ControlsPage/ResetKeysButton").emit_signal("pressed")
	await _frames(3)
	print("HUD_CHECK_REBIND_RESET=", SettingsManager.get_bind_text("open_character"), " | ", SettingsManager.get_bind_text("open_help"))
	await _shot("02b_settings_controls_after_reset")
	settings.queue_free()
	await _frames(3)

	# 游戏世界
	_world = load(WORLD_SCENE).instantiate()
	add_child(_world)
	await _frames(20)
	_hud = _world.get_node("HUD")
	_pause_menu = _world.get_node("PauseMenu")
	_pause_menu.visible = false
	_world.get_node("Player").set_physics_process(false)
	await _seconds(0.4)
	await _shot("03_hud_default")

	# 注入一份受伤/患病状态，检查条件进度条与方块人
	BodyManager.hp = 62.0
	BodyManager.satiety = 48.0
	BodyManager.hydration = 38.0
	BodyManager.fatigue = 74.0
	BodyManager.bleeding = 32.0
	BodyManager.pain = 45.0
	BodyManager.stress_load = 65.0
	BodyManager.diseases = [{ "type": "cold", "progress": 30.0, "timer": 3600.0 }]
	BodyManager.injuries = { "head": 2.0, "torso": 0.0, "leg": 5.0 }
	BodyManager.plague_infected = true
	BodyManager.plague_active = true
	BodyManager.plague = 45.0
	BodyManager.stats_changed.emit()
	await _seconds(0.4)
	await _shot("04_hud_injured")
	# 临时 buff/状态词条：应激发作、狂乱、酒劲回弹应以红色词条出现。
	BodyManager.stress_load = 80.0
	BodyManager.stress_burst_remaining = 180.0
	InventoryManager.active_effects.append({
		"kind": "fatigue_rebound",
		"remaining": 95.0,
		"amount": 15.0,
	})
	BodyManager.stats_changed.emit()
	await _seconds(0.4)
	var buff_box: Control = _hud.get("_buff_box")
	print("HUD_CHECK_BUFF_LINES=", buff_box.get_child_count() if buff_box != null else -1)
	if buff_box != null and buff_box.get_child_count() > 0:
		var first_buff: Label = buff_box.get_child(0) as Label
		print("HUD_CHECK_BUFF_COLOR=", first_buff.get_theme_color("font_color") if first_buff != null else Color.TRANSPARENT)
	await _shot("04b_buff_entries")
	InventoryManager.active_effects.clear()
	BodyManager.stress_burst_remaining = 0.0
	BodyManager.stress_load = 65.0
	BodyManager.stats_changed.emit()
	await _seconds(0.2)
	print("HUD_CHECK_BUFF_LINES_AFTER=", buff_box.get_child_count() if buff_box != null else -1)

	_hud.call("open_panel", "character")
	await _frames(6)
	await _shot("05_character_panel")
	_hud.call("close_panel")
	await _frames(3)

	_hud.call("open_panel", "help")
	await _frames(6)
	await _shot("06_help_panel")
	_hud.call("close_panel")
	await _frames(3)

	# 暂停菜单 + 暂停菜单内打开角色面板 + Esc 先关面板
	_pause_menu.call("open_menu")
	await _frames(4)
	await _shot("07_pause_menu")
	_hud.call("open_panel", "character")
	await _frames(5)
	await _shot("08_pause_menu_character")
	var esc := InputEventAction.new()
	esc.action = "ui_cancel"
	esc.pressed = true
	_pause_menu.call("_input", esc)
	await _frames(3)
	print("HUD_CHECK_ESC_PANEL_CLOSED=", not _hud.call("has_open_panel"), " PAUSE_VISIBLE=", _pause_menu.visible)
	_pause_menu.call("close_menu")
	await _frames(3)

	# HUD 快捷键开/关角色面板
	var open_char := InputEventAction.new()
	open_char.action = "open_character"
	open_char.pressed = true
	_hud.call("_input", open_char)
	await _frames(2)
	var opened_by_key: bool = _hud.call("has_open_panel")
	_hud.call("_input", open_char)
	await _frames(2)
	print("HUD_CHECK_KEY_TOGGLE_OPEN=", opened_by_key, " CLOSED=", not _hud.call("has_open_panel"))

	# 手动时间暂停时打开/关闭暂停菜单不应解除时间冻结
	TimeManager.set_time_speed(TimeManager.TimeSpeed.PAUSED)
	await _frames(2)
	_pause_menu.call("open_menu")
	_pause_menu.call("close_menu")
	await _frames(2)
	print("HUD_CHECK_TIME_PAUSE_KEPT=", get_tree().paused)
	TimeManager.set_time_speed(TimeManager.TimeSpeed.NORMAL)
	await _frames(2)

	# 改键后 HUD 提示同步
	SettingsManager.set_keybind_event("open_character", { "type": "key", "physical": KEY_K })
	await _frames(4)
	await _shot("09_hud_rebind_hint")
	SettingsManager.set_keybind_event("open_character", { "type": "key", "physical": KEY_C })

	# 消息流
	_hud.call("show_message", "获得：黑面包", "success")
	_hud.call("show_message", "流血不止，需要处理。", "danger")
	await _frames(4)
	await _shot("10_hud_toasts")

	# 高时间查看夜间色调（HUD 与时间高亮）
	TimeManager.elapsed_seconds = 23.0 * 3600.0
	await _seconds(0.3)
	await _shot("11_hud_night")

	BodyManager.reset_to_initial()
	print("HUD_CHECK_DONE")
	await _frames(3)
	get_tree().quit(0)

func _frames(count: int) -> void:
	for i in range(count):
		await get_tree().process_frame

func _seconds(seconds: float) -> void:
	await get_tree().create_timer(seconds).timeout

func _shot(file_name: String) -> void:
	if DisplayServer.get_name() == "headless":
		print("HUD_CHECK_SHOT_SKIPPED headless ", file_name)
		return
	await RenderingServer.frame_post_draw
	var image: Image = get_viewport().get_texture().get_image()
	if image == null:
		push_error("HUD_CHECK_NO_IMAGE " + file_name)
		return
	image.save_png(OUT_DIR + file_name + ".png")
	print("HUD_CHECK_SHOT ", file_name)
