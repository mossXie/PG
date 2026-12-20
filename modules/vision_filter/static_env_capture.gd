extends Node

## 静态环境捕获：用独立 SubViewport 只渲染静态地形层（visibility_layer bit1），
## 共享主 World2D 并同步主相机，输出"只有地形、没有动态实体"的纹理。
## 动态实体（玩家/NPC/物品，bit2）不会出现在该纹理中。
##
## 注意：视口渲染一个 CanvasItem 的条件是"该节点及其所有父节点都与 cull mask
## 共享一层"。静态节点自身在 bit1，因此静态父链（World 根、Cover 父节点）也
## 显式设到 bit1，使本 mask 可干净地只含 bit1；默认 bit0 的调试节点与后处理
## 节点因此不会泄漏进静态纹理。

const STATIC_CULL_MASK := 2  # bit1 静态地形

var _sub_viewport: SubViewport
var _capture_camera: Camera2D

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	call_deferred("_setup_viewport")  # 延迟到本帧场景树初始化完成后

func _setup_viewport() -> void:
	_sub_viewport = SubViewport.new()
	_sub_viewport.disable_3d = true
	_sub_viewport.transparent_bg = false
	_sub_viewport.canvas_cull_mask = STATIC_CULL_MASK
	_sub_viewport.render_target_clear_mode = SubViewport.CLEAR_MODE_ALWAYS
	_sub_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(_sub_viewport)
	# 相机
	_capture_camera = Camera2D.new()
	_capture_camera.enabled = true
	_capture_camera.position = Vector2.ZERO
	_sub_viewport.add_child(_capture_camera)
	_capture_camera.make_current()
	_sync_size()

func _process(_delta: float) -> void:
	if _sub_viewport == null:
		return
	_sync_size()
	_sub_viewport.world_2d = get_viewport().world_2d  # 每帧确保共享
	var main_cam: Camera2D = get_viewport().get_camera_2d()
	if main_cam:
		# 必须复制"全局"变换：主相机是 Player 子节点，其局部 transform 恒为原点，
		# 若复制局部 transform，捕获相机会停在世界原点，导致锥外地形变成不跟随的静态贴图。
		_capture_camera.global_transform = main_cam.global_transform
		_capture_camera.zoom = main_cam.zoom
		_capture_camera.offset = main_cam.offset
		_capture_camera.anchor_mode = main_cam.anchor_mode
		_capture_camera.ignore_rotation = main_cam.ignore_rotation
		_capture_camera.make_current()

func _sync_size() -> void:
	_sub_viewport.size = get_viewport().get_visible_rect().size

func get_sub_viewport() -> SubViewport:
	return _sub_viewport

func get_static_texture():
	if _sub_viewport == null:
		return null
	return _sub_viewport.get_texture()
