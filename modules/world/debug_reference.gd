extends Node2D

## 调试参考系：程序化绘制瓦片网格、关键半径同心环、坐标与比例尺。
## 仅用于开发期，正式版移除本节点。

const TILE: int = 48
const EXTENT: int = 1200
const FONT_SIZE: int = 12

# 关键半径（瓦片）与对应颜色
const RINGS := [
	{ "tiles": 2.1, "name": "近身 2.1", "color": Color(1.0, 0.85, 0.3) },
	{ "tiles": 4.6, "name": "夜间视野 4.6", "color": Color(0.5, 0.7, 1.0) },
	{ "tiles": 12.5, "name": "白天视野 12.5", "color": Color(0.6, 1.0, 0.6) },
	{ "tiles": 16.7, "name": "激活半径 16.7", "color": Color(1.0, 0.5, 0.5) },
]

func _ready() -> void:
	z_index = 1

func _draw() -> void:
	var font: Font = ThemeDB.fallback_font
	_draw_grid()
	_draw_axes()
	_draw_coordinates(font)
	_draw_rings(font)
	_draw_scale_bar(font)

func _draw_grid() -> void:
	var line_color := Color(1, 1, 1, 0.08)
	@warning_ignore("integer_division")
	var n: int = EXTENT / TILE
	for i in range(-n, n + 1):
		var p: int = i * TILE
		draw_line(Vector2(p, -EXTENT), Vector2(p, EXTENT), line_color, 1.0)
		draw_line(Vector2(-EXTENT, p), Vector2(EXTENT, p), line_color, 1.0)

func _draw_axes() -> void:
	var axis_color := Color(1, 1, 1, 0.25)
	draw_line(Vector2(-EXTENT, 0), Vector2(EXTENT, 0), axis_color, 1.5)
	draw_line(Vector2(0, -EXTENT), Vector2(0, EXTENT), axis_color, 1.5)

func _draw_coordinates(font: Font) -> void:
	var col := Color(1, 1, 1, 0.45)
	var step: int = TILE * 5
	@warning_ignore("integer_division")
	var n: int = EXTENT / step
	for gx in range(-n, n + 1):
		for gy in range(-n, n + 1):
			var pos: Vector2 = Vector2(gx * step + 4, gy * step - 4)
			draw_string(font, pos, "%d,%d" % [gx * 5, gy * 5],
				HORIZONTAL_ALIGNMENT_LEFT, -1, 10, col)

func _draw_rings(font: Font) -> void:
	for ring in RINGS:
		var radius: float = float(ring["tiles"]) * TILE
		var col: Color = ring["color"]
		draw_arc(Vector2.ZERO, radius, 0.0, TAU, 96, col, 2.0, true)
		var label: String = ring["name"]
		draw_string(font, Vector2(6.0, -radius - 4.0), label,
			HORIZONTAL_ALIGNMENT_LEFT, -1, FONT_SIZE, col)

func _draw_scale_bar(font: Font) -> void:
	var bar_len: int = TILE * 5
	var start := Vector2(-EXTENT + 60, EXTENT - 60)
	var col := Color(1, 1, 1, 0.8)
	draw_line(start, start + Vector2(bar_len, 0), col, 3.0)
	draw_line(start + Vector2(0, -6), start + Vector2(0, 6), col, 3.0)
	draw_line(start + Vector2(bar_len, -6), start + Vector2(bar_len, 6), col, 3.0)
	draw_string(font, start + Vector2(0, 22), "5 瓦片 = 5 视觉米",
		HORIZONTAL_ALIGNMENT_LEFT, -1, FONT_SIZE, col)
