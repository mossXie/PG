extends CanvasLayer

## 最上层拖拽预览。
## Godot 内置拖拽预览继承来源控件所在的 CanvasLayer：
## 从 HUD 快捷栏（layer 20）拖向背包面板（layer 40）时，预览会被面板盖住。
## 这里用独立的 layer 90 显示预览，拖拽数据/落点仍走引擎的拖放流程。

const PREVIEW_OFFSET := Vector2(12.0, 10.0)

var _preview: Control = null
var _grace_frames: int = 0

func _ready() -> void:
	layer = 90
	process_mode = Node.PROCESS_MODE_ALWAYS
	add_to_group("drag_preview_layer")
	set_process(false)
	set_process_input(true)

func show_preview(control: Control) -> void:
	if control == null:
		return
	clear_preview()
	_preview = control
	_preview.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_preview)
	_preview.position = get_viewport().get_mouse_position() + PREVIEW_OFFSET
	_grace_frames = 2
	set_process(true)

func clear_preview() -> void:
	if _preview != null and is_instance_valid(_preview):
		if _preview.get_parent() == self:
			remove_child(_preview)
		_preview.queue_free()
	_preview = null
	set_process(false)

func _input(event: InputEvent) -> void:
	if _preview == null:
		return
	if event is InputEventMouseMotion:
		_preview.position = event.position + PREVIEW_OFFSET
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and not event.pressed:
		clear_preview()

func _process(_delta: float) -> void:
	if _preview == null:
		set_process(false)
		return
	if _grace_frames > 0:
		_grace_frames -= 1
		return
	if not get_viewport().gui_is_dragging():
		clear_preview()
