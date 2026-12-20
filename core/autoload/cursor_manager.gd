extends Node

## 全局自定义鼠标指针：与背包/暂停菜单的深木金边 UI 风格一致。
## 游戏内持枪/持刺刀时由 HUD 准心层隐藏系统指针并绘制准心；
## 其余时候（主菜单、背包、暂停、设置、无武器）显示这里的自定义指针。

const ARROW_PATH := "res://assets/ui/cursors/cursor_arrow.png"
const HAND_PATH := "res://assets/ui/cursors/cursor_hand.png"

func _ready() -> void:
	add_to_group("cursor_manager")
	_apply_custom_cursors()

func _apply_custom_cursors() -> void:
	if ResourceLoader.exists(ARROW_PATH):
		var arrow := load(ARROW_PATH) as Texture2D
		if arrow != null:
			Input.set_custom_mouse_cursor(arrow, Input.CURSOR_ARROW, Vector2(2.0, 2.0))
	if ResourceLoader.exists(HAND_PATH):
		var hand := load(HAND_PATH) as Texture2D
		if hand != null:
			Input.set_custom_mouse_cursor(hand, Input.CURSOR_POINTING_HAND, Vector2(7.0, 2.0))

## 主菜单/纯 UI 场景调用：让自定义指针可见。
func show_ui_cursor() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
