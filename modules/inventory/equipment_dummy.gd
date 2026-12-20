extends Control

## 背包装备栏的方块人：与 HUD 身体方块人同风格，仅用于标示装备部位。
## 不读取身体伤病；真正的伤病显示仍在左下 HUD。

const BODY_COLOR := Color(0.66, 0.62, 0.52, 1.0)
const OUTLINE := Color(0.06, 0.05, 0.04, 1.0)

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE

func _draw() -> void:
	var w: float = size.x
	var h: float = size.y
	# 头
	_draw_part(Rect2(w * 0.32, 0.0, w * 0.36, h * 0.14))
	# 躯干
	_draw_part(Rect2(w * 0.20, h * 0.17, w * 0.60, h * 0.36))
	# 手臂
	_draw_part(Rect2(0.0, h * 0.18, w * 0.14, h * 0.33))
	_draw_part(Rect2(w * 0.86, h * 0.18, w * 0.14, h * 0.33))
	# 双腿
	_draw_part(Rect2(w * 0.25, h * 0.57, w * 0.21, h * 0.42))
	_draw_part(Rect2(w * 0.54, h * 0.57, w * 0.21, h * 0.42))

func _draw_part(rect: Rect2) -> void:
	draw_rect(rect, BODY_COLOR)
	draw_rect(rect, OUTLINE, false, 1.0)
