extends Node2D

## 太阳系统：驱动 DirectionalLight2D 模拟太阳东升西落（色温 + 方向阴影），
## 并统一 CanvasModulate 环境明暗（白天白、夜晚冷蓝黑）。
## 依据 L4-2 光照阶段（黎明/白昼/黄昏/夜间）与日出约 7:00、日落约 18:00。

const SUNRISE := 7.0
const SUNSET := 18.0
const SUN_MAX_ENERGY := 0.5
# 光方向：早晨光朝西（左, PI），傍晚光朝东（右, 0），随时间平滑转 180°
const LIGHT_ANGLE_MORNING := PI
const LIGHT_ANGLE_EVENING := 0.0
# 色温：晨昏暖橙、正午近白
const COLOR_WARM := Color(0.96, 0.62, 0.38)
const COLOR_NOON := Color(0.93, 0.94, 0.87)
# 环境：夜晚冷蓝黑、白天白
const COLOR_NIGHT_ENV := Color(0.05, 0.06, 0.09)
# SDF 软阴影：最大强度封顶（保留环境光、不纯黑），长度随太阳高度
# 新地图植被/道具更密，收短且减淡阴影，避免大片硬边黑块盖住地表材质
const SHADOW_MAX_STRENGTH := 0.34
const SHADOW_LEN_LONG := 230.0
const SHADOW_LEN_SHORT := 80.0

@onready var sun_light: DirectionalLight2D = $SunLight
@onready var canvas_modulate: CanvasModulate = get_node("../CanvasModulate")
@onready var shadow_material: ShaderMaterial = get_node("../SunShadow").material
var _flicker_time: float = 0.0

func _process(delta: float) -> void:
	var h: float = _hour_float()
	# 环境明暗已交由视野后处理（vision_filter）统一控制，CanvasModulate 保持白色不压暗
	canvas_modulate.color = Color.WHITE
	# 太阳仅在日出至日落间出现
	if h >= SUNRISE and h <= SUNSET:
		var t: float = (h - SUNRISE) / (SUNSET - SUNRISE)
		sun_light.rotation = lerp(LIGHT_ANGLE_MORNING, LIGHT_ANGLE_EVENING, t)
		# 高度曲线：晨昏为 0、正午最大
		sun_light.energy = sin(PI * t) * SUN_MAX_ENERGY
		# 色温：t 近两端暖、正午白
		var warmth: float = 1.0 - abs(2.0 * t - 1.0)
		sun_light.color = COLOR_WARM.lerp(COLOR_NOON, warmth)
		# SDF 软阴影：射线指向光源（传播方向取反）
		var propagate: Vector2 = Vector2(cos(sun_light.rotation), sin(sun_light.rotation))
		shadow_material.set_shader_parameter("light_dir", -propagate)
		# 太阳高度（0 晨昏—1 正午），决定阴影强度与长度
		var height: float = sin(PI * t)
		shadow_material.set_shader_parameter("strength", SHADOW_MAX_STRENGTH * height)
		shadow_material.set_shader_parameter("shadow_length", lerp(SHADOW_LEN_LONG, SHADOW_LEN_SHORT, height))
	else:
		sun_light.energy = 0.0
		shadow_material.set_shader_parameter("strength", 0.0)
	_update_point_lights(delta)

## 油灯/火把：白天被日光淹没，夜间恢复；并叠加火焰闪烁。
func _update_point_lights(delta: float) -> void:
	_flicker_time += delta
	var lights: Array = []
	_collect_point_lights(get_parent(), lights)
	var darkness: float = 1.0 - _daylight_factor(_hour_float())
	for light in lights:
		if not light.has_meta("base_energy"):
			light.set_meta("base_energy", light.energy)
		if not light.has_meta("base_color"):
			light.set_meta("base_color", light.color)
		var base_energy: float = float(light.get_meta("base_energy"))
		var base_color: Color = light.get_meta("base_color")
		var phase: float = float(light.get_instance_id() % 1000) * 0.01
		var flicker: float = (0.90 + 0.10 * sin(_flicker_time * 5.7 + phase)
			+ 0.05 * sin(_flicker_time * 11.3 + phase * 1.7))
		light.energy = base_energy * darkness * clamp(flicker, 0.0, 1.0)
		var color_wave: float = 0.5 + 0.5 * sin(_flicker_time * 4.1 + phase * 1.7)
		var warm_color := Color(base_color.r, base_color.g * 0.92, base_color.b * 0.80)
		light.color = base_color.lerp(warm_color, 0.35 * color_wave)

func _collect_point_lights(node: Node, out: Array) -> void:
	var player: Node = get_parent().get_node_or_null("Player")
	if node is PointLight2D:
		var light := node as PointLight2D
		if player != null and (light == player or player.is_ancestor_of(light)):
			return
		out.append(light)
	for child in node.get_children():
		_collect_point_lights(child, out)

func _hour_float() -> float:
	var day_seconds: float = fmod(TimeManager.elapsed_seconds, GameConstants.SECONDS_PER_GAME_DAY)
	return day_seconds / 3600.0

## 与玩家视野一致的昼夜系数：0（夜）—1（昼）
func _daylight_factor(h: float) -> float:
	if h < 6.0 or h >= 18.0:
		return 0.0
	if h < 8.0:
		return (h - 6.0) / 2.0
	if h < 16.0:
		return 1.0
	return 1.0 - (h - 16.0) / 2.0
