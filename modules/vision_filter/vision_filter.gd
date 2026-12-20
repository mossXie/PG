extends Polygon2D

## 视野后处理（世界空间全屏多边形）：锥内彩色原画，锥外静态地形模糊轮廓（无实体）。
## 放在世界画布以保证 2D SDF 遮挡可用；每帧跟随相机铺视口，最晚绘制。
## process_mode=ALWAYS：暂停菜单在场景初始化同帧即暂停，需保证本节点仍能更新参数。

const SHADER_PATH := "res://modules/vision_filter/vision_filter.gdshader"
const FOG_TEXTURE_PATH := "res://modules/vision_filter/fog_noise.png"
const TRANSITION_WIDTH_FACTOR := 0.6
const BLUR_AMOUNT := 1.5
const CONE_SOFTNESS := 0.75
const OUTSIDE_DARKEN_NIGHT := 0.02
const OUTSIDE_DARKEN_DAY := 0.34
const NEAR_INNER := 0.0
const NEAR_OUTER := 180.0
const NEAR_BRIGHTNESS_NIGHT := 0.44
const NEAR_BRIGHTNESS_DAY := 0.50
const FOG_SCALE_HIGH := 1000.0
const FOG_SCALE_LOW := 560.0
const FOG_PARALLAX_HIGH := 0.62
const FOG_PARALLAX_LOW := 0.86
const FOG_DRIFT_SPEED := 0.03
const FOG_STRENGTH_NIGHT := 0.28
const FOG_STRENGTH_DAY := 0.05
const MAX_LIGHTS := 16
const VIGNETTE_STRENGTH := 0.38

var _player: Node2D
var _static_capture: Node
var _mat: ShaderMaterial

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	z_index = 4000  # 确保在所有世界元素与太阳阴影之后绘制
	_player = get_node("../Player")
	_static_capture = get_node("../StaticEnvCapture")
	_mat = ShaderMaterial.new()
	_mat.shader = load(SHADER_PATH)
	material = _mat
	_mat.set_shader_parameter("fog_tex", load(FOG_TEXTURE_PATH))
	_mat.set_shader_parameter("blur_amount", BLUR_AMOUNT)
	_mat.set_shader_parameter("cone_softness", CONE_SOFTNESS)
	_mat.set_shader_parameter("outside_darken_night", OUTSIDE_DARKEN_NIGHT)
	_mat.set_shader_parameter("outside_darken_day", OUTSIDE_DARKEN_DAY)
	_mat.set_shader_parameter("near_inner", NEAR_INNER)
	_mat.set_shader_parameter("near_outer", NEAR_OUTER)
	_mat.set_shader_parameter("near_brightness_night", NEAR_BRIGHTNESS_NIGHT)
	_mat.set_shader_parameter("near_brightness_day", NEAR_BRIGHTNESS_DAY)
	_mat.set_shader_parameter("fog_scale_high", FOG_SCALE_HIGH)
	_mat.set_shader_parameter("fog_scale_low", FOG_SCALE_LOW)
	_mat.set_shader_parameter("fog_parallax_high", FOG_PARALLAX_HIGH)
	_mat.set_shader_parameter("fog_parallax_low", FOG_PARALLAX_LOW)
	_mat.set_shader_parameter("fog_drift_speed", FOG_DRIFT_SPEED)
	_mat.set_shader_parameter("fog_strength_night", FOG_STRENGTH_NIGHT)
	_mat.set_shader_parameter("fog_strength_day", FOG_STRENGTH_DAY)
	_mat.set_shader_parameter("light_count", 0)
	_mat.set_shader_parameter("player_light_tint", Vector3(1.0, 0.84, 0.56))
	_mat.set_shader_parameter("vignette_strength", VIGNETTE_STRENGTH)
	_update_filter()  # 立即初始化，避免首帧参数为 null

func _process(_delta: float) -> void:
	_update_filter()

func _update_filter() -> void:
	var cam := get_viewport().get_camera_2d()
	# 跟随相机，多边形覆盖整个可见区域（考虑 zoom）
	var vp_size: Vector2 = get_viewport().get_visible_rect().size
	var zoom: float = 1.0
	var cam_world_pos: Vector2 = Vector2.ZERO
	if cam:
		# 瞄准推镜头使用 Camera2D.offset；覆盖屏幕的视野多边形必须跟随
		# “实际屏幕中心”而不是角色位置，否则 offset 较大时多边形会滑出屏幕，
		# 导致视锥/遮罩失效，露出未处理的世界画面。
		cam_world_pos = cam.get_screen_center_position()
		global_position = cam_world_pos
		vp_size = vp_size / cam.zoom
		zoom = cam.zoom.x
	else:
		global_position = Vector2.ZERO
	var half: Vector2 = vp_size * 0.5
	polygon = PackedVector2Array([
		Vector2(-half.x, -half.y),
		Vector2(half.x, -half.y),
		Vector2(half.x, half.y),
		Vector2(-half.x, half.y),
	])
	# 世界坐标 -> 屏幕坐标（shader 用屏幕空间）
	var screen_pos: Vector2
	if cam:
		screen_pos = cam.get_canvas_transform() * _player.global_position
	else:
		screen_pos = get_viewport().get_canvas_transform() * _player.global_position
	var env_tex = _static_capture.get_static_texture()
	if env_tex != null:
		_mat.set_shader_parameter("env_tex", env_tex)
	_mat.set_shader_parameter("viewport_size", get_viewport().get_visible_rect().size)
	_mat.set_shader_parameter("player_screen_pos", screen_pos)
	_mat.set_shader_parameter("facing", _player.facing_angle)
	_mat.set_shader_parameter("player_light", 1.0 if _player.has_light else 0.0)
	_mat.set_shader_parameter("half_fov", deg_to_rad(_player.get_current_half_fov()))
	var clear_radius: float = _player.get_current_clear_radius()
	_mat.set_shader_parameter("clear_radius", clear_radius)
	_mat.set_shader_parameter("transition_width", clear_radius * TRANSITION_WIDTH_FACTOR)
	_mat.set_shader_parameter("camera_zoom", zoom)
	_mat.set_shader_parameter("camera_world_pos", cam_world_pos)
	_update_world_lights()
	_mat.set_shader_parameter("day_factor", _daylight_factor())

## 收集场内非玩家携带的 PointLight2D，把光源位置与半径传给 shader。
func _update_world_lights() -> void:
	var lights: Array = []
	_collect_world_lights(get_parent(), lights)
	var positions := PackedVector2Array()
	var radii := PackedFloat32Array()
	var colors := PackedVector3Array()
	var count: int = 0
	for light in lights:
		if count >= MAX_LIGHTS:
			break
		positions.append(light.global_position - _player.global_position)
		var size: float = 256.0
		if light.texture != null:
			size = float(max(light.texture.get_width(), light.texture.get_height()))
		var radius: float = size * 0.5 * light.texture_scale * max(abs(light.scale.x), abs(light.scale.y))
		radii.append(radius)
		colors.append(Vector3(light.color.r, light.color.g, light.color.b))
		count += 1
	while positions.size() < MAX_LIGHTS:
		positions.append(Vector2.ZERO)
	while radii.size() < MAX_LIGHTS:
		radii.append(0.0)
	while colors.size() < MAX_LIGHTS:
		colors.append(Vector3(1.0, 0.80, 0.48))
	_mat.set_shader_parameter("light_count", count)
	_mat.set_shader_parameter("light_positions", positions)
	_mat.set_shader_parameter("light_radii", radii)
	_mat.set_shader_parameter("light_colors", colors)

func _collect_world_lights(node: Node, out: Array) -> void:
	if node is PointLight2D:
		var light := node as PointLight2D
		if light.enabled and light.energy > 0.0 and light.is_visible_in_tree() and not _player.is_ancestor_of(light):
			out.append(light)
	for child in node.get_children():
		_collect_world_lights(child, out)

## 日光系数 0（深夜）—1（白昼），分段平滑，口径与 player 一致
func _daylight_factor() -> float:
	var h: float = fmod(TimeManager.elapsed_seconds, GameConstants.SECONDS_PER_GAME_DAY) / 3600.0
	if h < 6.0 or h >= 18.0:
		return 0.0
	if h < 8.0:
		return (h - 6.0) / 2.0
	if h < 16.0:
		return 1.0
	return 1.0 - (h - 16.0) / 2.0
