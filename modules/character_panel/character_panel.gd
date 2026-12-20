extends Control

## 游戏内角色面板（P0 只展示身体部分：属性、阶段、伤病、疾病、腐疫、应激、技能）。
## 打开时由 HUD 调用 refresh() 冻结刷新；数据只读 BodyManager。

signal close_requested

const UI_THEME := preload("res://core/themes/menu_theme.tres")
const STAT_BAR := preload("res://modules/hud/stat_bar.gd")

const HUNGER_TEXT := ["正常", "空腹", "虚弱", "酮症适应", "耗竭", "衰竭"]
const THIRST_TEXT := ["正常", "口渴", "口干", "重度脱水", "危及生命"]
const FATIGUE_TEXT := ["正常", "微累", "疲劳", "极度困倦", "瘫倒"]
const STRESS_TEXT := ["正常", "紧绷", "透支", "枯竭"]
const PLAGUE_TEXT := ["正常", "微热乏力", "发热疼痛", "恶化迟缓", "濒临转化", "转化"]
const DISEASE_TEXT := {
	"cold": "风寒",
	"pneumonia": "肺炎",
	"dysentery": "痢疾",
	"wound_infection": "伤口感染",
	"sepsis": "败血症",
}
const SKILL_TEXT := [
	["discipline", "纪律"],
	["survival", "生存"],
	["medical", "医疗"],
	["plague_knowledge", "腐疫知识"],
	["load", "负重"],
]

const BAR_HP := Color(0.68, 0.24, 0.2, 1.0)
const BAR_SATIETY := Color(0.68, 0.54, 0.3, 1.0)
const BAR_HYDRATION := Color(0.36, 0.52, 0.62, 1.0)
const BAR_FATIGUE := Color(0.48, 0.42, 0.6, 1.0)
const BAR_PANIC := Color(0.80, 0.32, 0.24, 1.0)
const BAR_BLEED := Color(0.75, 0.18, 0.16, 1.0)
const BAR_PAIN := Color(0.72, 0.48, 0.26, 1.0)
const BAR_PLAGUE := Color(0.46, 0.58, 0.3, 1.0)

var _content: VBoxContainer
var _bars: Dictionary = {}
var _labels: Dictionary = {}

func _ready() -> void:
	theme = UI_THEME
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	_build()
	visible = false

func _build() -> void:
	var overlay := ColorRect.new()
	overlay.color = Color(0.0, 0.0, 0.0, 0.72)
	overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	overlay.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(overlay)
	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(center)

	var panel := PanelContainer.new()
	panel.custom_minimum_size = Vector2(720.0, 520.0)
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.075, 0.065, 0.055, 0.97)
	style.border_color = Color(0.36, 0.31, 0.24, 1.0)
	style.set_border_width_all(2)
	style.set_corner_radius_all(0)
	style.content_margin_left = 18.0
	style.content_margin_right = 18.0
	style.content_margin_top = 12.0
	style.content_margin_bottom = 12.0
	panel.add_theme_stylebox_override("panel", style)
	center.add_child(panel)

	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 8)
	panel.add_child(vbox)
	var title := Label.new()
	title.text = "角色"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 28)
	title.add_theme_color_override("font_color", Color(0.92, 0.85, 0.7))
	vbox.add_child(title)

	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	vbox.add_child(scroll)
	_content = VBoxContainer.new()
	_content.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_content.add_theme_constant_override("separation", 3)
	scroll.add_child(_content)

	_add_section("身体状态")
	_add_bar("hp", "生命", BAR_HP)
	_add_bar("satiety", "饱腹", BAR_SATIETY)
	_add_bar("hydration", "水分", BAR_HYDRATION)
	_add_bar("fatigue", "疲劳", BAR_FATIGUE)
	_add_bar("panic", "恐慌", BAR_PANIC)
	_add_bar("bleed", "流血", BAR_BLEED)
	_add_bar("pain", "疼痛", BAR_PAIN)
	_add_bar("plague", "腐疫", BAR_PLAGUE)
	_add_info("time")
	_add_info("stages")
	_add_info("satiety_cap")
	_add_info("disease")
	_add_info("plague")
	_add_info("stress")
	_add_info("injury")
	_add_info("environment")

	_add_section("技能")
	_add_info("skills")
	_add_info("load")

	var hint := Label.new()
	hint.text = "Esc 返回"
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hint.add_theme_font_size_override("font_size", 12)
	hint.add_theme_color_override("font_color", Color(0.62, 0.58, 0.5))
	vbox.add_child(hint)
	var close_button := Button.new()
	close_button.text = "返回"
	close_button.focus_mode = Control.FOCUS_NONE
	close_button.custom_minimum_size = Vector2(0.0, 30.0)
	close_button.add_theme_font_size_override("font_size", 13)
	close_button.pressed.connect(func() -> void: close_requested.emit())
	vbox.add_child(close_button)
	refresh()

func _add_section(title: String) -> void:
	var label := Label.new()
	label.text = title
	label.add_theme_font_size_override("font_size", 18)
	label.add_theme_color_override("font_color", Color(0.85, 0.72, 0.48))
	_content.add_child(label)

func _add_bar(key: String, title: String, color: Color) -> void:
	var bar = STAT_BAR.new()
	bar.title_text = title
	bar.show_value = true
	bar.label_width = 48.0
	bar.bar_min_width = 300.0
	bar.bar_height = 7.0
	bar.label_font_size = 15
	bar.value_font_size = 13
	_content.add_child(bar)
	bar.set_bar(0.0, 100.0, color)
	_bars[key] = bar

func _add_info(key: String) -> void:
	var label := Label.new()
	label.add_theme_font_size_override("font_size", 14)
	label.add_theme_color_override("font_color", Color(0.82, 0.78, 0.66))
	label.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
	_content.add_child(label)
	_labels[key] = label

func refresh() -> void:
	if _content == null:
		return
	_bars["hp"].set_bar(BodyManager.hp, 100.0, BAR_HP)
	_bars["satiety"].set_bar(BodyManager.satiety, 100.0, BAR_SATIETY)
	_bars["hydration"].set_bar(BodyManager.hydration, 100.0, BAR_HYDRATION)
	_bars["fatigue"].set_bar(BodyManager.fatigue, 100.0, BAR_FATIGUE)
	_bars["panic"].set_bar(BodyManager.panic, 100.0, BAR_PANIC)
	_bars["bleed"].set_bar(BodyManager.bleeding, 100.0, BAR_BLEED)
	_bars["pain"].set_bar(BodyManager.pain, 100.0, BAR_PAIN)
	_bars["bleed"].visible = BodyManager.bleeding > 0.0
	_bars["pain"].visible = BodyManager.pain > 0.0

	var pk: float = float(BodyManager.skills.get("plague_knowledge", 1.0))
	var latent_detected: bool = pk >= 8.0 and BodyManager.plague_infected and not BodyManager.plague_active
	var show_plague: bool = BodyManager.plague_active or latent_detected
	_bars["plague"].visible = show_plague
	_bars["plague"].set_bar(BodyManager.plague, 100.0, BAR_PLAGUE)

	var hour_f: float = fmod(TimeManager.elapsed_seconds, GameConstants.SECONDS_PER_GAME_DAY) / 3600.0
	_labels["time"].text = "第 %d 天  %s · %s%s" % [
		TimeManager.get_day(),
		TimeManager.get_time_string(),
		_period_name(hour_f),
		" · 睡眠中" if TimeManager.is_sleeping() else "",
	]
	_labels["stages"].text = "饥饿：%s（%.1f 小时未进食）　口渴：%s（%.1f 小时未饮水）　疲劳：%s（连续清醒 %.1f 小时）" % [
		HUNGER_TEXT[clampi(BodyManager.get_hunger_stage(), 0, 5)],
		BodyManager.hours_since_meal,
		THIRST_TEXT[clampi(BodyManager.get_thirst_stage(), 0, 4)],
		BodyManager.hours_since_drink,
		FATIGUE_TEXT[clampi(BodyManager.get_fatigue_stage(), 0, 4)],
		BodyManager.awake_seconds / 3600.0,
	]
	_labels["satiety_cap"].text = "饱腹上限：%.0f / 100（由营养储备决定；HUD 中表现为饱腹条缩短）" % BodyManager.get_satiety_cap()
	_labels["disease"].text = "疾病：" + _disease_detail()
	var plague_text := "正常（未察觉异常）"
	if latent_detected:
		plague_text = "已感染（潜伏期）"
	elif BodyManager.plague_active:
		plague_text = PLAGUE_TEXT[clampi(BodyManager.get_plague_stage(), 0, 5)]
	_labels["plague"].text = "腐疫：%s（医疗/腐疫知识 ≥6 显示准确档位，≥8 可辨别潜伏感染）" % plague_text
	var stress_text: String = STRESS_TEXT[clampi(BodyManager.get_stress_stage(), 0, 3)]
	if BodyManager.is_stress_burst_active():
		stress_text += "　爆发剩余 %d:%02d" % [int(BodyManager.stress_burst_remaining / 60.0), int(BodyManager.stress_burst_remaining) % 60]
	_labels["stress"].text = "应激：%s（负荷 %.0f / 100）" % [stress_text, BodyManager.stress_load]
	_labels["injury"].text = "伤病：" + _injury_detail()
	_labels["environment"].text = "环境：" + _environment_detail()
	_labels["skills"].text = _skills_detail()
	var total_weight: float = InventoryManager.get_total_weight()
	var capacity: float = InventoryManager.get_capacity()
	var ratio: float = InventoryManager.get_weight_ratio()
	_labels["load"].text = "负重：%.2f / %.2f kg（%.0f%%）%s（背包 %d 格 / 快捷栏 %d 格，共 %d 件）" % [
		total_weight,
		capacity,
		ratio * 100.0,
		"，已超重" if ratio > 1.0 else "",
		InventoryManager.get_slot_count(),
		InventoryManager.get_quickbar_count(),
		InventoryManager.get_total_item_count(),
	]

func _period_name(hour_f: float) -> String:
	if hour_f >= 6.0 and hour_f < 8.0:
		return "黎明"
	if hour_f >= 8.0 and hour_f < 16.0:
		return "白天"
	if hour_f >= 16.0 and hour_f < 18.0:
		return "黄昏"
	return "夜晚"

func _disease_detail() -> String:
	if BodyManager.diseases.is_empty():
		return "无"
	var parts := PackedStringArray()
	for d in BodyManager.diseases:
		var kind: String = String(d.get("type", ""))
		var name: String = String(DISEASE_TEXT.get(kind, kind))
		parts.append("%s（进度 %.0f）" % [name, float(d.get("progress", 0.0))])
	return "、".join(parts)

func _injury_detail() -> String:
	var parts := PackedStringArray()
	for def in [["head", "头部"], ["torso", "躯干"], ["leg", "腿部"]]:
		var hours: float = float(BodyManager.injuries.get(def[0], 0.0))
		if hours > 0.0:
			parts.append("%s重伤（剩余 %.1f 小时）" % [def[1], hours])
	if BodyManager.permanent_leg_amputation:
		parts.append("腿部永久截肢")
	if parts.is_empty():
		return "无"
	return "、".join(parts)

func _environment_detail() -> String:
	var parts := PackedStringArray()
	if BodyManager.environmental_wet:
		parts.append("潮湿")
	if BodyManager.environmental_cold:
		parts.append("寒冷")
	if BodyManager.environmental_swamp:
		parts.append("沼泽")
	if BodyManager.environmental_heat:
		parts.append("高温")
	if parts.is_empty():
		return "无"
	return "、".join(parts)

func _skills_detail() -> String:
	var parts := PackedStringArray()
	for def in SKILL_TEXT:
		var level: float = float(BodyManager.skills.get(def[0], 1.0))
		parts.append("%s %.1f" % [def[1], level])
	return "　".join(parts)
