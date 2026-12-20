extends Node2D

## 轻量战斗特效：枪口焰、烟、弹道、命中火花、刺刀弧光。
## 只负责短时绘制，不参与碰撞/伤害。

var kind: String = "flash"
var duration: float = 0.1
var elapsed: float = 0.0
var color: Color = Color(1.0, 0.86, 0.5, 1.0)
var end_point: Vector2 = Vector2.ZERO
var radius: float = 14.0
var arc_from: float = -0.6
var arc_to: float = 0.6

func _ready() -> void:
	z_index = 80
	z_as_relative = false
	var mat := CanvasItemMaterial.new()
	mat.light_mode = CanvasItemMaterial.LIGHT_MODE_UNSHADED
	material = mat
	set_process(true)

func _process(delta: float) -> void:
	elapsed += delta
	queue_redraw()
	if elapsed >= duration:
		queue_free()

func _draw() -> void:
	var t: float = clampf(elapsed / maxf(0.001, duration), 0.0, 1.0)
	var alpha: float = 1.0 - t
	match kind:
		"flash":
			draw_circle(Vector2.ZERO, radius * (0.55 + 0.45 * (1.0 - t)), Color(color.r, color.g, color.b, alpha * 0.85))
			draw_circle(Vector2.ZERO, radius * 0.35, Color(1.0, 0.96, 0.82, alpha))
		"smoke":
			draw_circle(Vector2(0.0, -8.0 * t), radius + 14.0 * t, Color(0.80, 0.80, 0.76, 0.24 * alpha))
			draw_circle(Vector2(4.0, -14.0 * t), radius * 0.7 + 10.0 * t, Color(0.70, 0.70, 0.68, 0.18 * alpha))
		"tracer":
			draw_line(Vector2.ZERO, end_point, Color(color.r, color.g, color.b, 0.95 * alpha), 2.0, true)
		"impact":
			for i in range(6):
				var ang: float = float(i) * TAU / 6.0 + 0.3
				var r: float = radius * (0.35 + 0.65 * t)
				var p := Vector2.from_angle(ang) * r
				draw_line(p * 0.35, p, Color(1.0, 0.90, 0.62, alpha), 1.5, true)
			draw_circle(Vector2.ZERO, 3.0 * alpha, Color(1.0, 0.96, 0.82, alpha))
		"slash":
			draw_arc(Vector2.ZERO, radius, arc_from, arc_to, 18, Color(color.r, color.g, color.b, 0.82 * alpha), 3.0, true)
			draw_arc(Vector2.ZERO, radius * 0.75, arc_from + 0.12, arc_to - 0.12, 14, Color(1.0, 1.0, 0.9, 0.42 * alpha), 1.0, true)
		"thrust":
			draw_line(Vector2.ZERO, Vector2(radius, 0.0), Color(color.r, color.g, color.b, 0.88 * alpha), 2.5, true)
			draw_line(Vector2(radius * 0.25, -2.0), Vector2(radius, 0.0), Color(1.0, 1.0, 0.9, 0.40 * alpha), 1.0, true)
		_:
			draw_circle(Vector2.ZERO, radius, Color(color.r, color.g, color.b, alpha))
