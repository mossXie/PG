extends Node2D

## 太阳系统：驱动 DirectionalLight2D 模拟太阳东升西落（色温 + 方向阴影），
## 并统一 CanvasModulate 环境明暗（白天白、夜晚冷蓝黑）。
## 依据 L4-2 光照阶段（黎明/白昼/黄昏/夜间）与日出约 7:00、日落约 18:00。

const SUNRISE := 7.0
const SUNSET := 18.0
const SUN_MAX_ENERGY := 1.1
# 光方向：早晨光朝西（左, PI），傍晚光朝东（右, 0），随时间平滑转 180°
const LIGHT_ANGLE_MORNING := PI
const LIGHT_ANGLE_EVENING := 0.0
# 色温：晨昏暖橙、正午近白
const COLOR_WARM := Color(1.0, 0.58, 0.32)
const COLOR_NOON := Color(1.0, 0.97, 0.9)
# 环境：夜晚冷蓝黑、白天白
const COLOR_NIGHT_ENV := Color(0.05, 0.06, 0.09)
# SDF 软阴影：最大强度封顶（保留环境光、不纯黑），长度随太阳高度
const SHADOW_MAX_STRENGTH := 0.55
const SHADOW_LEN_LONG := 300.0
const SHADOW_LEN_SHORT := 120.0

@onready var sun_light: DirectionalLight2D = $SunLight
@onready var canvas_modulate: CanvasModulate = get_node("../CanvasModulate")
@onready var shadow_material: ShaderMaterial = get_node("../SunShadow").material

func _process(_delta: float) -> void:
	var h: float = _hour_float()
	var day_factor: float = _daylight_factor(h)
	# 环境明暗：白天白、夜晚冷蓝黑
	canvas_modulate.color = COLOR_NIGHT_ENV.lerp(Color.WHITE, day_factor)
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
