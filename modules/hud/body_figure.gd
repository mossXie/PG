extends Control

## 身体 HUD 的方块人：只读 BodyManager，显示头部/躯干/腿部重伤与腿部截肢。
## 火柴/方块人采用简单色块，不做精细解剖。

const NORMAL_COLOR := Color(0.66, 0.62, 0.52, 1.0)
const INJURED_COLOR := Color(0.82, 0.26, 0.19, 1.0)
const OUTLINE_COLOR := Color(0.06, 0.05, 0.04, 1.0)

var _part_styles: Dictionary = {}
var _leg_right: Panel

func _ready() -> void:
	custom_minimum_size = Vector2(40.0, 62.0)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_make_part("head", Rect2(14.0, 0.0, 13.0, 11.0))
	_make_part("torso", Rect2(10.0, 13.0, 21.0, 22.0))
	_make_part("arm_left", Rect2(4.0, 14.0, 5.0, 20.0))
	_make_part("arm_right", Rect2(32.0, 14.0, 5.0, 20.0))
	_make_part("leg_left", Rect2(12.0, 37.0, 8.0, 25.0))
	_leg_right = _make_part("leg_right", Rect2(21.0, 37.0, 8.0, 25.0))
	refresh()

func _make_part(part_name: String, rect: Rect2) -> Panel:
	var part := Panel.new()
	part.name = part_name
	part.position = rect.position
	part.size = rect.size
	part.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var style := StyleBoxFlat.new()
	style.bg_color = NORMAL_COLOR
	style.border_color = OUTLINE_COLOR
	style.set_border_width_all(1)
	style.set_corner_radius_all(0)
	part.add_theme_stylebox_override("panel", style)
	_part_styles[part_name] = style
	add_child(part)
	return part

func refresh() -> void:
	if _part_styles.is_empty():
		return
	var head_hurt: bool = float(BodyManager.injuries.get("head", 0.0)) > 0.0
	var torso_hurt: bool = float(BodyManager.injuries.get("torso", 0.0)) > 0.0
	var leg_hurt: bool = BodyManager.has_leg_injury()
	_part_styles["head"].bg_color = INJURED_COLOR if head_hurt else NORMAL_COLOR
	_part_styles["torso"].bg_color = INJURED_COLOR if torso_hurt else NORMAL_COLOR
	_part_styles["arm_left"].bg_color = NORMAL_COLOR
	_part_styles["arm_right"].bg_color = NORMAL_COLOR
	_part_styles["leg_left"].bg_color = INJURED_COLOR if leg_hurt else NORMAL_COLOR
	_part_styles["leg_right"].bg_color = INJURED_COLOR if leg_hurt else NORMAL_COLOR
	if _leg_right != null:
		# 永久截肢：右腿色块直接消失，作为简单可读的标记
		_leg_right.visible = not BodyManager.permanent_leg_amputation
