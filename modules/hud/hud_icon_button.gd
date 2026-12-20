extends Button

## HUD 左上角图标按钮：只画简单图形，不放文字；名称通过 tooltip 提示。

const ICON_COLOR := Color(0.82, 0.78, 0.66, 1.0)

var kind: String = "character"

func _ready() -> void:
	custom_minimum_size = Vector2(28.0, 28.0)
	focus_mode = Control.FOCUS_NONE
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	add_theme_stylebox_override("normal", _make_style(Color(0.06, 0.055, 0.05, 0.82)))
	add_theme_stylebox_override("hover", _make_style(Color(0.16, 0.14, 0.11, 0.9)))
	add_theme_stylebox_override("pressed", _make_style(Color(0.24, 0.2, 0.15, 0.95)))
	add_theme_stylebox_override("disabled", _make_style(Color(0.06, 0.055, 0.05, 0.5)))
	add_theme_stylebox_override("focus", StyleBoxEmpty.new())

func _make_style(bg: Color) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = bg
	style.border_color = Color(0.42, 0.38, 0.3, 0.9)
	style.set_border_width_all(1)
	style.set_corner_radius_all(0)
	return style

func _draw() -> void:
	var w: float = size.x
	var h: float = size.y
	var c: Color = ICON_COLOR
	match kind:
		"character":
			draw_rect(Rect2(w * 0.36, h * 0.16, w * 0.28, h * 0.26), c)
			draw_rect(Rect2(w * 0.26, h * 0.46, w * 0.48, h * 0.34), c)
		"inventory":
			draw_rect(Rect2(w * 0.28, h * 0.36, w * 0.44, h * 0.42), c)
			draw_arc(Vector2(w * 0.5, h * 0.36), w * 0.12, PI, TAU, 8, c, 2.0)
			draw_rect(Rect2(w * 0.28, h * 0.46, w * 0.44, h * 0.06), Color(0.07, 0.06, 0.05, 1.0))
		"help":
			var font: Font = get_theme_font("font")
			draw_string(font, Vector2(0.0, h * 0.72), "?", HORIZONTAL_ALIGNMENT_CENTER, w, 20, c)
		"menu":
			for i in range(3):
				draw_rect(Rect2(w * 0.24, h * (0.28 + 0.17 * i), w * 0.52, maxf(2.0, h * 0.07)), c)
