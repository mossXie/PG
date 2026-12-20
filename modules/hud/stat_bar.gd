extends HBoxContainer

## 身体 HUD 进度条：标签 + 进度条（可选数值）。
## 只负责显示；数据由 HUD / 角色面板刷新时写入。

var title_text: String = ""
var show_value: bool = false
var label_width: float = 40.0
var bar_min_width: float = 100.0
var bar_height: float = 12.0
var label_font_size: int = 14
var value_font_size: int = 12

var _label: Label
var _bar: ProgressBar
var _value_label: Label
var _fill_style: StyleBoxFlat

func _ready() -> void:
	add_theme_constant_override("separation", 6)
	size_flags_horizontal = Control.SIZE_EXPAND_FILL

	_label = Label.new()
	_label.text = title_text
	_label.custom_minimum_size = Vector2(label_width, 0.0)
	_label.add_theme_font_size_override("font_size", label_font_size)
	_label.add_theme_color_override("font_outline_color", Color(0.03, 0.03, 0.025, 0.95))
	_label.add_theme_constant_override("outline_size", 3)
	_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	add_child(_label)

	_bar = ProgressBar.new()
	_bar.show_percentage = false
	_bar.min_value = 0.0
	_bar.max_value = 100.0
	_bar.value = 0.0
	_bar.custom_minimum_size = Vector2(bar_min_width, bar_height)
	_bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(0.05, 0.045, 0.04, 0.92)
	bg.border_color = Color(0.3, 0.27, 0.22, 1.0)
	bg.set_border_width_all(1)
	bg.set_corner_radius_all(0)
	_bar.add_theme_stylebox_override("background", bg)
	_fill_style = StyleBoxFlat.new()
	_fill_style.bg_color = Color(0.62, 0.24, 0.2, 1.0)
	_fill_style.set_corner_radius_all(0)
	_bar.add_theme_stylebox_override("fill", _fill_style)
	add_child(_bar)

	if show_value:
		_value_label = Label.new()
		_value_label.add_theme_font_size_override("font_size", value_font_size)
		_value_label.add_theme_color_override("font_outline_color", Color(0.03, 0.03, 0.025, 0.95))
		_value_label.add_theme_constant_override("outline_size", 3)
		_value_label.custom_minimum_size = Vector2(38.0, 0.0)
		_value_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		_value_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		add_child(_value_label)

## 写入当前值/最大值；color 传入负红分量时不改颜色。
func set_bar(value: float, max_value: float, color: Color = Color(-1.0, 0.0, 0.0)) -> void:
	if _bar == null:
		return
	var safe_max: float = maxf(max_value, 0.001)
	_bar.max_value = safe_max
	_bar.value = clampf(value, 0.0, safe_max)
	if color.r >= 0.0:
		_fill_style.bg_color = color
	if _value_label != null:
		_value_label.text = str(roundi(value))

func set_value_text(text: String) -> void:
	if _value_label != null:
		_value_label.text = text
