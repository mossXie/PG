extends Control

## 游戏内帮助与操作说明面板（M12）。
## 键位文本实时读取 SettingsManager，改键后再次打开即同步。

signal close_requested

const UI_THEME := preload("res://core/themes/menu_theme.tres")
const BIND_LABELS := [
	["move_up", "向上移动"],
	["move_down", "向下移动"],
	["move_left", "向左移动"],
	["move_right", "向右移动"],
	["sprint", "冲刺"],
	["crouch", "潜行"],
	["aim", "瞄准"],
	["open_character", "角色面板"],
	["open_inventory", "背包面板"],
	["open_help", "帮助面板"],
	["interact", "交互 / 拾取"],
]
const FIXED_KEYS := [
	["暂停 / 返回", "Esc"],
	["快捷栏", "1—5（使用快捷栏里的物品）"],
	["武器", "Q 切换武器槽　R 装填　F 刺刀模式　X 切换劈砍/刺"],
	["瞄准 / 格挡", "枪械按住右键瞄准；冷兵器按住右键格挡，刚举起的短暂窗口为弹反"],
	["镜头缩放", "鼠标滚轮"],
	["调试信息", "F3"],
	["切换携带光源", "L（调试占位）"],
]
const TIPS := [
	"饱腹与水分会随时间下降；过低会削弱行动，归零后会持续掉血。",
	"疲劳、应激、恐慌会放慢装填并增大瞄准散布；纪律等级越高，恐慌增长越慢、装填失手风险越低。",
	"受伤会带来流血与疼痛：流血不止会持续失血，疼痛会影响移动与瞄准。",
	"腐疫经丧尸咬抓、腐尸伤口等途径传播；潜伏期可处理清除，发作后不可自愈。",
	"生命归零、腐疫达到 100、长期脱水或饥饿都会导致死亡。",
	"背包可查看全部 327 件物品的数据与说明；靠近地面物品按交互键拾取，水井可长按打水。",
	"背包浮窗可按住标题栏拖动；把背包方格拖到快捷栏，或把快捷栏物品拖回背包，可移动、交换或合并。",
	"背包左侧是装备栏：把衣帽、鞋裤等拖到对应身体部位，把装具拖到肩/腰/背等格子；拖回背包即可卸下。",
	"有耐久的物品会在格子底部显示耐久条；拖拽时会连同物品小图块一起拖动。",
	"装备栏的防御值已接入减伤：轻=1、中=2、重=3，每点减伤 4%，上限 40%；主动格挡另行减伤。",
	"枪械要先按住右键瞄准：准心（鼠标点 + 外圈）只在瞄准时出现，此时左键开火；R 装填，Q 切换武器槽。",
	"准心的中心小点贴鼠标，外圈会滞后并随重量/操控、疲劳、应激、恐慌、移动、转身与距离变化；子弹以圆心为中心，最大散布不超过外圈。",
	"瞄准时把鼠标移到画面边缘会推动镜头向远处查看，松开右键后镜头自动回到人物；白天瞄准视锥收得很窄、可视距离大幅变远，夜间只收窄视锥，不延长距离。",
	"装填默认 8 秒并可移动；应激爆发会缩短 2—3 秒但可能失手追加 1—3 秒；恐慌过高且敌人在 15m 内会强制中断（进度保留、定装弹不退还）。",
	"刺刀装枪后按 F 在射击/刺刀模式间切换，刺刀模式左键直刺；其他冷兵器右键手持，劈砍/刺双模式按 X 切换。",
	"疲劳、应激、恐慌会增大瞄准圆；受伤会提高恐慌，远离敌人 50m 以上才恢复，应激爆发会显著降低恐慌。",
	"恐慌会让近战挥击更慢、伤害更低，并让刺/劈方向随机偏离；应激爆发时进入“狂乱”，近战攻速提高但方向更不稳。",
	"冷兵器按住右键进入格挡：正面来袭时按武器格挡值减伤；刚举起的短暂窗口内可弹反。恐慌会降低格挡效果与弹反窗口。",
	"应激发作、狂乱、酒劲回弹等临时效果会以红色词条显示在左下角状态区，效果结束自动消失。",
	"主菜单“靶场”有 10/20/34/50/80m 练习靶和一个约 13m 的敌军标记靶；敌军标记仅用于测试，不与常规地图物体重叠。",
	"当前版本尚未接入：搜刮容器、制作、情报地图、日志、声望等。",
]

var _bind_labels: Dictionary = {}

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
	panel.custom_minimum_size = Vector2(760.0, 540.0)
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
	title.text = "帮助与操作说明"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 26)
	title.add_theme_color_override("font_color", Color(0.92, 0.85, 0.7))
	vbox.add_child(title)

	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	vbox.add_child(scroll)
	var content := VBoxContainer.new()
	content.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	content.add_theme_constant_override("separation", 4)
	scroll.add_child(content)

	_add_section(content, "操作（可在 设置 → 控制 中重新绑定）")
	for def in BIND_LABELS:
		var label := Label.new()
		label.add_theme_font_size_override("font_size", 15)
		label.add_theme_color_override("font_color", Color(0.84, 0.8, 0.68))
		content.add_child(label)
		_bind_labels[def[0]] = label
	for def in FIXED_KEYS:
		var label := Label.new()
		label.text = "%s：%s" % [def[0], def[1]]
		label.add_theme_font_size_override("font_size", 15)
		label.add_theme_color_override("font_color", Color(0.7, 0.66, 0.56))
		content.add_child(label)

	_add_section(content, "生存要点")
	for tip in TIPS:
		var label := Label.new()
		label.text = "· " + tip
		label.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
		label.add_theme_font_size_override("font_size", 14)
		label.add_theme_color_override("font_color", Color(0.8, 0.76, 0.65))
		content.add_child(label)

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

func _add_section(parent: VBoxContainer, text: String) -> void:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", 18)
	label.add_theme_color_override("font_color", Color(0.85, 0.72, 0.48))
	parent.add_child(label)

func refresh() -> void:
	for def in BIND_LABELS:
		var action: String = def[0]
		if _bind_labels.has(action):
			var label: Label = _bind_labels[action]
			label.text = "%s：%s" % [def[1], SettingsManager.get_bind_text(action)]
