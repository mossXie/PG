extends Button

## 纯文字按钮悬停放大效果：鼠标进入放大到 1.08，离开复位，围绕中心缩放。

const ANIM_TIME := 0.12
const HOVER_SCALE := 1.08

func _ready() -> void:
	pivot_offset = size / 2
	mouse_entered.connect(_on_mouse_entered)
	mouse_exited.connect(_on_mouse_exited)

func _on_mouse_entered() -> void:
	var tween := create_tween()
	tween.tween_property(self, "scale", Vector2(HOVER_SCALE, HOVER_SCALE), ANIM_TIME)

func _on_mouse_exited() -> void:
	var tween := create_tween()
	tween.tween_property(self, "scale", Vector2.ONE, ANIM_TIME)
