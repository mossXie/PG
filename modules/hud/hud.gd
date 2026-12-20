extends CanvasLayer

## 游戏内 HUD（layer 20）+ 覆盖面板层（layer 40）。
## 只读取 TimeManager / BodyManager / Player / SaveManager / SettingsManager 的数据。
## 面板打开时冻结游戏；Esc 由暂停菜单统一分发（见 pause_menu.gd）。

const UI_THEME := preload("res://core/themes/menu_theme.tres")
const STAT_BAR := preload("res://modules/hud/stat_bar.gd")
const BODY_FIGURE := preload("res://modules/hud/body_figure.gd")
const ICON_BUTTON := preload("res://modules/hud/hud_icon_button.gd")
const QUICKBAR_CELL := preload("res://modules/inventory/quickbar_cell.gd")
const COMBAT_CROSSHAIR := preload("res://modules/hud/combat_crosshair.gd")
const CHARACTER_PANEL := preload("res://modules/character_panel/character_panel.tscn")
const INVENTORY_PANEL := preload("res://modules/inventory/inventory_panel.tscn")
const HELP_PANEL := preload("res://modules/help_panel/help_panel.tscn")
const DRAG_PREVIEW_LAYER := preload("res://modules/inventory/drag_preview_layer.gd")

const STRESS_TEXT := ["正常", "紧绷", "透支", "枯竭"]
const PLAGUE_TEXT := ["正常", "微热乏力", "发热疼痛", "恶化迟缓", "濒临转化", "转化"]
const DISEASE_TEXT := {
	"cold": "风寒",
	"pneumonia": "肺炎",
	"dysentery": "痢疾",
	"wound_infection": "伤口感染",
	"sepsis": "败血症",
}

const HUNGER_MESSAGES := ["", "开始感到饥饿。", "身体虚弱，行动变慢。", "进入酮症适应期。", "饥饿耗竭，随时可能眩晕。", "身体到达衰竭边缘！"]
const THIRST_MESSAGES := ["", "开始口渴。", "口干舌燥，行动变慢。", "重度脱水，视野开始晃动。", "濒临生命危险！"]
const FATIGUE_MESSAGES := ["", "感到疲倦。", "疲劳明显，动作变慢。", "困倦难支，随时可能打盹。", "体力耗尽，倒头就睡。"]
const STRESS_MESSAGES := ["", "精神紧绷。", "应激透支。", "应激枯竭。"]
const PLAGUE_MESSAGES := ["", "身体微微发热…", "发热疼痛。", "病情正在恶化。", "濒临转化！"]
const BLEED_MESSAGES := ["", "伤口开始渗血。", "流血不止，需要处理。", "大量失血！", "动脉出血，命悬一线！"]
const PAIN_MESSAGES := ["", "疼痛影响动作。", "疼痛难忍。", "剧痛袭来，可能休克。"]

const BAR_HP := Color(0.68, 0.24, 0.2, 1.0)
const BAR_SATIETY := Color(0.68, 0.54, 0.3, 1.0)
const BAR_HYDRATION := Color(0.36, 0.52, 0.62, 1.0)
const BAR_FATIGUE := Color(0.48, 0.42, 0.6, 1.0)
const BAR_PANIC := Color(0.80, 0.32, 0.24, 1.0)
const BAR_BLEED := Color(0.75, 0.18, 0.16, 1.0)
const BAR_PAIN := Color(0.72, 0.48, 0.26, 1.0)
const BAR_PLAGUE := Color(0.46, 0.58, 0.3, 1.0)

const BODY_PANEL_WIDTH := 200.0

var _root: Control
var _body_panel: PanelContainer
var _figure: Control
var _bars: Dictionary = {}
var _plague_label: Label
var _stress_label: Label
var _disease_label: Label
var _buff_box: VBoxContainer
var _stance_label: Label
var _noise_label: Label
var _hint_label: Label
var _clock_label: Label
var _buttons: Dictionary = {}
var _toast_box: VBoxContainer
var _panel_layer: CanvasLayer
var _drag_preview_layer: CanvasLayer
var _panels: Dictionary = {}
var _open_panel: String = ""
var _paused_before_panel: bool = false
var _player: Node = null
var _pause_menu: Node = null
var _refresh_accum: float = 0.0
var _stage_cache: Dictionary = {}
var _interaction: Node = null
var _prompt_panel: PanelContainer
var _prompt_label: Label
var _prompt_bar: ProgressBar
var _quickbar: HBoxContainer
var _quickbar_slots: Array = []
var _load_label: Label
var _stance_panel: PanelContainer
var _reload_box: HBoxContainer
var _reload_bar: ProgressBar
var _reload_label: Label
var _crosshair_layer: CanvasLayer
var _crosshair: Control

func _ready() -> void:
	add_to_group("hud")
	if get_parent() != null:
		_player = get_parent().get_node_or_null("Player")
		_pause_menu = get_parent().get_node_or_null("PauseMenu")
	_build_root()
	_build_top_left()
	_build_body_panel()
	_build_stance_panel()
	_build_quickbar()
	_build_interaction_prompt()
	_build_reload_bar()
	_build_crosshair()
	_build_toasts()
	_build_panels()
	_record_initial_stages()
	_refresh_clock()
	_refresh_body()
	_refresh_stance()
	_refresh_tooltips()
	_refresh_inventory_hud()
	if SaveManager.has_signal("autosaved"):
		SaveManager.autosaved.connect(_on_autosaved)
	EventBus.day_changed.connect(_on_day_changed)
	EventBus.sleep_state_changed.connect(_on_sleep_state_changed)
	EventBus.hud_message.connect(_on_hud_message)
	SettingsManager.settings_changed.connect(_refresh_tooltips)
	InventoryManager.inventory_changed.connect(_refresh_inventory_hud)

func _process(delta: float) -> void:
	# 交互进度条每帧刷新，保证长按进度线性平滑。
	_refresh_interaction()
	_refresh_reload_bar()
	_refresh_accum += delta
	if _refresh_accum < 0.15:
		return
	_refresh_accum = 0.0
	_refresh_clock()
	_refresh_stance()
	_refresh_body()
	_refresh_inventory_hud()
	if _open_panel != "":
		var panel: Control = _panels[_open_panel]
		if panel.has_method("refresh"):
			panel.call("refresh")

# =====================================================================
# 构建
# =====================================================================

func _build_root() -> void:
	_root = Control.new()
	_root.name = "HudRoot"
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.theme = UI_THEME
	add_child(_root)

func _make_panel_style() -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	# 透明 HUD 底板：不画背景与边框，仅保留少量内边距
	style.bg_color = Color(0.0, 0.0, 0.0, 0.0)
	style.border_color = Color(0.0, 0.0, 0.0, 0.0)
	style.set_border_width_all(0)
	style.content_margin_left = 2.0
	style.content_margin_right = 2.0
	style.content_margin_top = 1.0
	style.content_margin_bottom = 1.0
	return style

func _build_top_left() -> void:
	var bar := HBoxContainer.new()
	bar.name = "MenuButtons"
	bar.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT)
	bar.offset_left = 10.0
	bar.offset_top = 8.0
	bar.offset_right = 190.0
	bar.offset_bottom = 36.0
	bar.add_theme_constant_override("separation", 4)
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(bar)
	var defs := [["character", "角色"], ["inventory", "背包"], ["help", "帮助"], ["menu", "菜单"]]
	for def in defs:
		var btn = ICON_BUTTON.new()
		btn.kind = def[0]
		btn.tooltip_text = def[1]
		btn.pressed.connect(_on_icon_pressed.bind(def[0]))
		bar.add_child(btn)
		_buttons[def[0]] = btn

	_clock_label = Label.new()
	_clock_label.name = "ClockLabel"
	_clock_label.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT)
	_clock_label.offset_left = 12.0
	_clock_label.offset_top = 42.0
	_clock_label.offset_right = 420.0
	_clock_label.offset_bottom = 66.0
	_clock_label.add_theme_font_size_override("font_size", 16)
	_clock_label.add_theme_color_override("font_color", Color(0.9, 0.85, 0.72))
	_clock_label.add_theme_color_override("font_outline_color", Color(0.03, 0.03, 0.025, 0.95))
	_clock_label.add_theme_constant_override("outline_size", 4)
	_root.add_child(_clock_label)

	_load_label = _make_info_label()
	_load_label.name = "LoadLabel"
	_load_label.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT)
	_load_label.offset_left = 12.0
	_load_label.offset_top = 68.0
	_load_label.offset_right = 420.0
	_load_label.offset_bottom = 88.0
	_load_label.add_theme_font_size_override("font_size", 12)
	_load_label.add_theme_color_override("font_color", Color(0.85, 0.4, 0.3))
	_load_label.visible = false
	_root.add_child(_load_label)

func _build_body_panel() -> void:
	_body_panel = PanelContainer.new()
	_body_panel.name = "BodyPanel"
	_body_panel.add_theme_stylebox_override("panel", _make_panel_style())
	_body_panel.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	_body_panel.offset_left = 10.0
	_body_panel.offset_right = 10.0 + BODY_PANEL_WIDTH
	_body_panel.offset_top = -240.0
	_body_panel.offset_bottom = -8.0
	_body_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_body_panel)

	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 2)
	_body_panel.add_child(vbox)

	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 5)
	vbox.add_child(top)
	_figure = BODY_FIGURE.new()
	_figure.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	top.add_child(_figure)

	var bars_box := VBoxContainer.new()
	bars_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	bars_box.add_theme_constant_override("separation", 2)
	top.add_child(bars_box)
	for def in [["hp", "生命", BAR_HP], ["satiety", "饱腹", BAR_SATIETY], ["hydration", "水分", BAR_HYDRATION], ["fatigue", "疲劳", BAR_FATIGUE], ["panic", "恐慌", BAR_PANIC]]:
		var bar = STAT_BAR.new()
		bar.title_text = def[1]
		bar.label_width = 24.0
		bar.bar_min_width = 45.0
		bar.bar_height = 5.0
		bar.label_font_size = 11
		bars_box.add_child(bar)
		bar.set_bar(0.0, 100.0, def[2])
		_bars[def[0]] = bar

	for def in [["bleed", "流血", BAR_BLEED], ["pain", "疼痛", BAR_PAIN], ["plague", "腐疫", BAR_PLAGUE]]:
		var bar = STAT_BAR.new()
		bar.title_text = def[1]
		bar.label_width = 24.0
		bar.bar_min_width = 45.0
		bar.bar_height = 5.0
		bar.label_font_size = 11
		bar.visible = false
		vbox.add_child(bar)
		bar.set_bar(0.0, 100.0, def[2])
		_bars[def[0]] = bar

	_plague_label = _make_info_label()
	vbox.add_child(_plague_label)
	_stress_label = _make_info_label()
	vbox.add_child(_stress_label)
	_disease_label = _make_info_label()
	_disease_label.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
	vbox.add_child(_disease_label)
	# 临时 buff/状态词条：只在生效时出现，红色显示；效果结束自动移除。
	_buff_box = VBoxContainer.new()
	_buff_box.add_theme_constant_override("separation", 0)
	vbox.add_child(_buff_box)
	_fit_body_panel()

func _make_info_label() -> Label:
	var label := Label.new()
	label.add_theme_font_size_override("font_size", 11)
	label.add_theme_color_override("font_color", Color(0.8, 0.76, 0.64))
	label.add_theme_color_override("font_outline_color", Color(0.03, 0.03, 0.025, 0.95))
	label.add_theme_constant_override("outline_size", 3)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return label

func _fit_body_panel() -> void:
	if _body_panel == null:
		return
	var h: float = _body_panel.get_combined_minimum_size().y
	_body_panel.offset_top = -8.0 - h

func _build_stance_panel() -> void:
	var panel := PanelContainer.new()
	panel.name = "StancePanel"
	_stance_panel = panel
	panel.add_theme_stylebox_override("panel", _make_panel_style())
	panel.set_anchors_preset(Control.PRESET_TOP_LEFT)
	panel.offset_left = 10.0
	panel.offset_top = 92.0
	panel.offset_right = 520.0
	panel.offset_bottom = 158.0
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(panel)
	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 2)
	panel.add_child(vbox)
	_stance_label = _make_info_label()
	_stance_label.add_theme_font_size_override("font_size", 13)
	vbox.add_child(_stance_label)
	_noise_label = _make_info_label()
	vbox.add_child(_noise_label)
	_hint_label = _make_info_label()
	_hint_label.add_theme_font_size_override("font_size", 10)
	_hint_label.add_theme_color_override("font_color", Color(0.62, 0.58, 0.5))
	vbox.add_child(_hint_label)

func _build_toasts() -> void:
	_toast_box = VBoxContainer.new()
	_toast_box.name = "Toasts"
	_toast_box.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	_toast_box.offset_left = -340.0
	_toast_box.offset_top = 62.0
	_toast_box.offset_right = -10.0
	_toast_box.offset_bottom = 420.0
	_toast_box.add_theme_constant_override("separation", 4)
	_toast_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_toast_box)

func _build_quickbar() -> void:
	_quickbar = HBoxContainer.new()
	_quickbar.name = "Quickbar"
	_quickbar.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	_quickbar.offset_left = -130.0
	_quickbar.offset_right = 130.0
	_quickbar.offset_top = -58.0
	_quickbar.offset_bottom = -12.0
	_quickbar.alignment = BoxContainer.ALIGNMENT_CENTER
	_quickbar.add_theme_constant_override("separation", 3)
	_quickbar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_quickbar)
	for i in range(InventoryManager.QUICKBAR_SLOTS):
		var cell = QUICKBAR_CELL.new()
		cell.name = "QuickSlot%d" % (i + 1)
		cell.slot_index = i
		_quickbar.add_child(cell)
		_quickbar_slots.append(cell)

func _build_interaction_prompt() -> void:
	_prompt_panel = PanelContainer.new()
	_prompt_panel.name = "InteractionPrompt"
	_prompt_panel.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	_prompt_panel.offset_left = -150.0
	_prompt_panel.offset_right = 150.0
	_prompt_panel.offset_top = -116.0
	_prompt_panel.offset_bottom = -76.0
	_prompt_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_prompt_panel.visible = false
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.05, 0.045, 0.04, 0.86)
	style.border_color = Color(0.45, 0.4, 0.32, 0.9)
	style.set_border_width_all(1)
	style.set_corner_radius_all(0)
	style.content_margin_left = 10.0
	style.content_margin_right = 10.0
	style.content_margin_top = 4.0
	style.content_margin_bottom = 4.0
	_prompt_panel.add_theme_stylebox_override("panel", style)
	_root.add_child(_prompt_panel)
	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 3)
	_prompt_panel.add_child(vbox)
	_prompt_label = Label.new()
	_prompt_label.text = ""
	_prompt_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_prompt_label.add_theme_font_size_override("font_size", 13)
	_prompt_label.add_theme_color_override("font_color", Color(0.93, 0.87, 0.72))
	_prompt_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vbox.add_child(_prompt_label)
	_prompt_bar = ProgressBar.new()
	_prompt_bar.custom_minimum_size = Vector2(0.0, 4.0)
	_prompt_bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_prompt_bar.show_percentage = false
	_prompt_bar.max_value = 1.0
	_prompt_bar.step = 0.001
	_prompt_bar.visible = false
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(0.16, 0.14, 0.11, 0.95)
	var fg := StyleBoxFlat.new()
	fg.bg_color = Color(0.8, 0.64, 0.34, 1.0)
	_prompt_bar.add_theme_stylebox_override("background", bg)
	_prompt_bar.add_theme_stylebox_override("fill", fg)
	vbox.add_child(_prompt_bar)

func _build_reload_bar() -> void:
	_reload_box = HBoxContainer.new()
	_reload_box.name = "ReloadBox"
	_reload_box.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	_reload_box.offset_left = -230.0
	_reload_box.offset_right = 230.0
	_reload_box.offset_top = -78.0
	_reload_box.offset_bottom = -64.0
	_reload_box.alignment = BoxContainer.ALIGNMENT_CENTER
	_reload_box.add_theme_constant_override("separation", 6)
	_reload_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_reload_box.visible = false
	_root.add_child(_reload_box)
	_reload_label = Label.new()
	_reload_label.text = "装填"
	_reload_label.add_theme_font_size_override("font_size", 9)
	_reload_label.add_theme_color_override("font_color", Color(0.58, 0.80, 0.46))
	_reload_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_reload_box.add_child(_reload_label)
	_reload_bar = ProgressBar.new()
	_reload_bar.custom_minimum_size = Vector2(150.0, 4.0)
	_reload_bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_reload_bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_reload_bar.show_percentage = false
	_reload_bar.max_value = 100.0
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(0.10, 0.09, 0.075, 0.95)
	bg.set_corner_radius_all(0)
	var fg := StyleBoxFlat.new()
	fg.bg_color = Color(0.40, 0.72, 0.33, 1.0)
	fg.set_corner_radius_all(0)
	_reload_bar.add_theme_stylebox_override("background", bg)
	_reload_bar.add_theme_stylebox_override("fill", fg)
	_reload_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_reload_box.add_child(_reload_bar)

func _build_crosshair() -> void:
	_crosshair_layer = CanvasLayer.new()
	_crosshair_layer.name = "ReticleLayer"
	_crosshair_layer.layer = 50
	_crosshair_layer.process_mode = Node.PROCESS_MODE_ALWAYS
	add_child(_crosshair_layer)
	_crosshair = COMBAT_CROSSHAIR.new()
	_crosshair.name = "CombatCrosshair"
	_crosshair_layer.add_child(_crosshair)

func _build_panels() -> void:
	_panel_layer = CanvasLayer.new()
	_panel_layer.name = "HudPanels"
	_panel_layer.layer = 40
	_panel_layer.process_mode = Node.PROCESS_MODE_ALWAYS
	add_child(_panel_layer)
	_drag_preview_layer = DRAG_PREVIEW_LAYER.new()
	_drag_preview_layer.name = "DragPreviewLayer"
	add_child(_drag_preview_layer)
	for def in [["character", CHARACTER_PANEL], ["inventory", INVENTORY_PANEL], ["help", HELP_PANEL]]:
		var panel: Control = def[1].instantiate()
		panel.visible = false
		panel.connect("close_requested", close_panel)
		_panel_layer.add_child(panel)
		_panels[def[0]] = panel

# =====================================================================
# 数据刷新
# =====================================================================

func _refresh_clock() -> void:
	var hour_f: float = fmod(TimeManager.elapsed_seconds, GameConstants.SECONDS_PER_GAME_DAY) / 3600.0
	var text := "第 %d 天  %s · %s" % [TimeManager.get_day(), TimeManager.get_time_string(), _period_name(hour_f)]
	if TimeManager.is_sleeping():
		text += " · 睡眠中"
	_clock_label.text = text

func _period_name(hour_f: float) -> String:
	if hour_f >= 6.0 and hour_f < 8.0:
		return "黎明"
	if hour_f >= 8.0 and hour_f < 16.0:
		return "白天"
	if hour_f >= 16.0 and hour_f < 18.0:
		return "黄昏"
	return "夜晚"

func _refresh_body() -> void:
	_bars["hp"].set_bar(BodyManager.hp, 100.0, BAR_HP)
	_bars["satiety"].set_bar(BodyManager.satiety, 100.0, BAR_SATIETY)
	_bars["hydration"].set_bar(BodyManager.hydration, 100.0, BAR_HYDRATION)
	_bars["fatigue"].set_bar(BodyManager.fatigue, 100.0, BAR_FATIGUE)
	_bars["panic"].set_bar(BodyManager.panic, 100.0, BAR_PANIC)

	_set_bar_visible("bleed", BodyManager.bleeding > 0.0)
	_set_bar_visible("pain", BodyManager.pain > 0.0)
	_bars["bleed"].set_bar(BodyManager.bleeding, 100.0, BAR_BLEED)
	_bars["pain"].set_bar(BodyManager.pain, 100.0, BAR_PAIN)

	var pk: float = float(BodyManager.skills.get("plague_knowledge", 1.0))
	var latent_detected: bool = pk >= 8.0 and BodyManager.plague_infected and not BodyManager.plague_active
	var show_plague: bool = BodyManager.plague_active or latent_detected
	_set_bar_visible("plague", show_plague)
	_bars["plague"].set_bar(BodyManager.plague, 100.0, BAR_PLAGUE)

	var plague_text := "腐疫：正常"
	if latent_detected:
		plague_text = "腐疫：已感染（潜伏）"
	elif BodyManager.plague_active:
		plague_text = "腐疫：" + PLAGUE_TEXT[clampi(BodyManager.get_plague_stage(), 0, 5)]
	_plague_label.text = plague_text

	var stress_text: String = STRESS_TEXT[clampi(BodyManager.get_stress_stage(), 0, 3)]
	_stress_label.text = "应激：" + stress_text
	_disease_label.text = "疾病：" + _disease_summary()
	_refresh_buffs()
	_figure.call("refresh")
	_check_stage_transitions()
	_fit_body_panel()

func _refresh_buffs() -> void:
	if _buff_box == null:
		return
	for child in _buff_box.get_children():
		_buff_box.remove_child(child)
		child.queue_free()
	var lines: Array[String] = []
	if BodyManager.is_stress_burst_active():
		var stress_time: String = _format_remaining(BodyManager.stress_burst_remaining)
		lines.append("应激发作 %s" % stress_time)
		lines.append("狂乱（近战） %s" % stress_time)
	for effect in InventoryManager.active_effects:
		if String(effect.get("kind", "")) == "fatigue_rebound":
			lines.append("酒劲回弹 %s" % _format_remaining(float(effect.get("remaining", 0.0))))
	if lines.is_empty():
		return
	for text in lines:
		var label: Label = _make_info_label()
		label.text = text
		label.add_theme_color_override("font_color", Color(0.95, 0.38, 0.32))
		label.add_theme_font_size_override("font_size", 11)
		_buff_box.add_child(label)

func _format_remaining(seconds: float) -> String:
	var total: int = maxi(0, int(ceil(seconds)))
	return "%d:%02d" % [total / 60, total % 60]

func _set_bar_visible(key: String, visible_now: bool) -> bool:
	var bar: Control = _bars[key]
	if bar.visible == visible_now:
		return false
	bar.visible = visible_now
	return true

func _disease_summary() -> String:
	if BodyManager.diseases.is_empty():
		return "无"
	var worst_name := ""
	var worst_progress := -1.0
	for d in BodyManager.diseases:
		var progress: float = float(d.get("progress", 0.0))
		if progress > worst_progress:
			worst_progress = progress
			var kind: String = String(d.get("type", ""))
			worst_name = String(DISEASE_TEXT.get(kind, kind))
	return worst_name

func _refresh_stance() -> void:
	if _player == null:
		_stance_label.text = "姿态：—"
		_noise_label.text = "噪音：—"
		return
	var state: int = int(_player.get("move_state")) if _player.get("move_state") != null else 0
	var state_text := "站立"
	match state:
		1:
			state_text = "步行"
		2:
			state_text = "潜行"
		3:
			state_text = "冲刺"
	if _player.has_method("is_guarding") and bool(_player.call("is_guarding")):
		state_text += " · 格挡"
	elif _player.has_method("is_aiming") and bool(_player.call("is_aiming")):
		state_text += " · 瞄准"
	_stance_label.text = "姿态：" + state_text
	var noise := 0.0
	if _player.has_method("get_noise_radius"):
		noise = float(_player.call("get_noise_radius"))
	if noise <= 0.0:
		_noise_label.text = "噪音：静止"
	else:
		_noise_label.text = "噪音：%.1f 瓦片" % noise

func _refresh_tooltips() -> void:
	if _buttons.has("character"):
		_buttons["character"].tooltip_text = "角色（%s）" % SettingsManager.get_bind_text("open_character")
	if _buttons.has("inventory"):
		_buttons["inventory"].tooltip_text = "背包（%s）" % SettingsManager.get_bind_text("open_inventory")
	if _buttons.has("help"):
		_buttons["help"].tooltip_text = "帮助（%s）" % SettingsManager.get_bind_text("open_help")
	if _buttons.has("menu"):
		_buttons["menu"].tooltip_text = "菜单（Esc）"
	if _hint_label != null:
		_hint_label.text = "角色 %s　背包 %s　交互 %s　Q切换　R装填　F刺刀模式　X劈/刺　右键瞄准/格挡　Esc菜单" % [
			SettingsManager.get_bind_text("open_character"),
			SettingsManager.get_bind_text("open_inventory"),
			SettingsManager.get_bind_text("interact"),
		]

func _refresh_inventory_hud() -> void:
	if _quickbar == null:
		return
	for i in range(_quickbar_slots.size()):
		_quickbar_slots[i].call("refresh")
	if _load_label != null:
		var ratio: float = InventoryManager.get_weight_ratio()
		_load_label.visible = ratio > 1.0
		if ratio > 1.0:
			_load_label.text = "超重：%.1f / %.1f kg（%d%%）" % [
				InventoryManager.get_total_weight(),
				InventoryManager.get_capacity(),
				int(round(ratio * 100.0)),
			]
func _refresh_reload_bar() -> void:
	if _reload_box == null:
		return
	var active: bool = false
	var interrupted: bool = false
	var progress: float = 0.0
	if _player != null and _player.has_method("is_reloading"):
		active = bool(_player.call("is_reloading"))
		interrupted = _player.has_method("is_reload_interrupted") and bool(_player.call("is_reload_interrupted"))
		if active or interrupted:
			progress = float(_player.call("get_reload_progress"))
	_reload_box.visible = active or interrupted
	if not _reload_box.visible:
		return
	_reload_bar.value = clampf(progress, 0.0, 1.0) * 100.0
	var remaining: float = 0.0
	if _player.has_method("get_reload_seconds_remaining"):
		remaining = float(_player.call("get_reload_seconds_remaining"))
	var status: String = ""
	if _player.has_method("get_reload_status_text"):
		status = String(_player.call("get_reload_status_text"))
	if _reload_label != null:
		if interrupted:
			_reload_label.text = "装填中断 %.1fs · %s" % [remaining, status]
		else:
			_reload_label.text = "装填 %.1fs" % remaining
			if status != "":
				_reload_label.text += " · " + status

func _refresh_interaction() -> void:
	if _interaction == null or not is_instance_valid(_interaction):
		_interaction = get_tree().get_first_node_in_group("interaction_manager")
	var text := ""
	if _interaction != null and _interaction.has_method("get_prompt_text"):
		text = String(_interaction.call("get_prompt_text"))
	var show_prompt: bool = text != "" and _open_panel == "" and not (_pause_menu != null and _pause_menu.visible)
	if _prompt_panel != null:
		_prompt_panel.visible = show_prompt
		if show_prompt:
			_prompt_label.text = text
			var hold: float = 0.0
			var progress: float = 0.0
			if _interaction.has_method("get_hold_time"):
				hold = float(_interaction.call("get_hold_time"))
			if _interaction.has_method("get_hold_progress"):
				progress = float(_interaction.call("get_hold_progress"))
			_prompt_bar.visible = hold > 0.0
			_prompt_bar.set_value_no_signal(progress)
		elif _prompt_bar != null:
			_prompt_bar.visible = false

# =====================================================================
# 阶段提示（C2）
# =====================================================================

func _record_initial_stages() -> void:
	_stage_cache = {
		"hunger": BodyManager.get_hunger_stage(),
		"thirst": BodyManager.get_thirst_stage(),
		"fatigue": BodyManager.get_fatigue_stage(),
		"stress": BodyManager.get_stress_stage(),
		"plague": BodyManager.get_plague_stage() if BodyManager.plague_active else 0,
		"bleed": BodyManager.get_bleeding_stage(),
		"pain": BodyManager.get_pain_stage(),
	}

func _check_stage_transitions() -> void:
	_track_stage("hunger", BodyManager.get_hunger_stage(), HUNGER_MESSAGES, "warning")
	_track_stage("thirst", BodyManager.get_thirst_stage(), THIRST_MESSAGES, "warning")
	_track_stage("fatigue", BodyManager.get_fatigue_stage(), FATIGUE_MESSAGES, "warning")
	_track_stage("stress", BodyManager.get_stress_stage(), STRESS_MESSAGES, "warning")
	_track_stage("plague", BodyManager.get_plague_stage() if BodyManager.plague_active else 0, PLAGUE_MESSAGES, "danger")
	_track_stage("bleed", BodyManager.get_bleeding_stage(), BLEED_MESSAGES, "danger")
	_track_stage("pain", BodyManager.get_pain_stage(), PAIN_MESSAGES, "warning")

func _track_stage(key: String, stage: int, messages: Array, kind: String) -> void:
	if not _stage_cache.has(key):
		_stage_cache[key] = stage
		return
	var old: int = int(_stage_cache[key])
	if stage > old and stage >= 1 and stage < messages.size():
		show_message(String(messages[stage]), kind)
	_stage_cache[key] = stage

# =====================================================================
# 消息流（C1）
# =====================================================================

func show_message(text: String, kind: String = "info") -> void:
	if _toast_box == null:
		return
	while _toast_box.get_child_count() >= 5:
		var oldest: Node = _toast_box.get_child(0)
		_toast_box.remove_child(oldest)
		oldest.queue_free()
	var panel := PanelContainer.new()
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.05, 0.045, 0.04, 0.86)
	style.border_color = _toast_color(kind)
	style.set_border_width_all(1)
	style.content_margin_left = 8.0
	style.content_margin_right = 8.0
	style.content_margin_top = 4.0
	style.content_margin_bottom = 4.0
	panel.add_theme_stylebox_override("panel", style)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.size_flags_horizontal = Control.SIZE_SHRINK_END
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", 14)
	label.add_theme_color_override("font_color", Color(0.9, 0.86, 0.74))
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(label)
	_toast_box.add_child(panel)
	var tween := create_tween()
	tween.tween_interval(3.2)
	tween.tween_property(panel, "modulate:a", 0.0, 0.8)
	tween.tween_callback(panel.queue_free)

func _toast_color(kind: String) -> Color:
	match kind:
		"warning":
			return Color(0.75, 0.55, 0.25, 1.0)
		"danger":
			return Color(0.7, 0.25, 0.2, 1.0)
		"success":
			return Color(0.4, 0.58, 0.35, 1.0)
	return Color(0.45, 0.4, 0.32, 1.0)

func _on_autosaved() -> void:
	show_message("已自动存档", "info")

func _on_day_changed(day: int) -> void:
	show_message("第 %d 天" % day, "info")

func _on_sleep_state_changed(is_sleeping: bool) -> void:
	show_message("你睡着了…" if is_sleeping else "你醒来了。", "info")

func _on_hud_message(text: String, kind: String) -> void:
	show_message(text, kind)

# =====================================================================
# 面板与输入
# =====================================================================

func _on_icon_pressed(kind: String) -> void:
	match kind:
		"character":
			toggle_panel("character")
		"inventory":
			toggle_panel("inventory")
		"help":
			toggle_panel("help")
		"menu":
			_toggle_pause_menu()

func _toggle_pause_menu() -> void:
	if _open_panel != "":
		close_panel()
	if _pause_menu != null and _pause_menu.has_method("toggle_menu"):
		_pause_menu.toggle_menu()
	_refresh_interaction()

func toggle_panel(panel_name: String) -> void:
	if _open_panel == panel_name:
		close_panel()
	else:
		open_panel(panel_name)

func open_panel(panel_name: String) -> void:
	if not _panels.has(panel_name):
		return
	if _open_panel == panel_name:
		return
	if _open_panel == "":
		_paused_before_panel = get_tree().paused
		get_tree().paused = true
	else:
		var old: Control = _panels[_open_panel]
		old.visible = false
	_open_panel = panel_name
	var panel: Control = _panels[panel_name]
	panel.visible = true
	# 背包浮窗需要与底部快捷栏同时存在以便拖拽；其它面板仍隐藏 HUD 底层。
	_root.visible = panel_name == "inventory"
	if panel.has_method("on_open"):
		panel.call("on_open")
	if panel.has_method("refresh"):
		panel.call("refresh")

func close_panel() -> void:
	if _open_panel == "":
		return
	var panel: Control = _panels[_open_panel]
	panel.visible = false
	_open_panel = ""
	_root.visible = true
	get_tree().paused = _paused_before_panel

func has_open_panel() -> bool:
	return _open_panel != ""

## 供暂停菜单在收到 Esc 时调用：有面板则关闭并返回 true。
func consume_escape() -> bool:
	if _open_panel == "":
		return false
	close_panel()
	return true

func _input(event: InputEvent) -> void:
	if _pause_menu != null and _pause_menu.visible and _open_panel == "":
		return
	if event.is_action_pressed("open_character"):
		get_viewport().set_input_as_handled()
		toggle_panel("character")
	elif event.is_action_pressed("open_inventory"):
		get_viewport().set_input_as_handled()
		toggle_panel("inventory")
	elif event.is_action_pressed("open_help"):
		get_viewport().set_input_as_handled()
		toggle_panel("help")
	elif event is InputEventKey and event.pressed and not event.echo and _open_panel == "":
		var code: int = event.physical_keycode if event.physical_keycode != 0 else event.keycode
		if code >= KEY_1 and code <= KEY_5:
			get_viewport().set_input_as_handled()
			InventoryManager.use_quickbar(code - KEY_1)
