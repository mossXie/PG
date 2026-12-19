extends CharacterBody2D

## 玩家角色：移动四态状态机、鼠标朝向、移动噪音、身体修正与视野光。
## 依据 L1-1 空间基准、L1-2 移动潜行规范与 L4-2 昼夜光照。

enum MoveState { IDLE, WALK, CROUCH, SPRINT }

# 各状态基础速率（像素/秒 = 瓦片/秒 × 48）
var _base_speeds: Dictionary = {
	MoveState.IDLE: 0.0,
	MoveState.WALK: GameConstants.SPEED_WALK * GameConstants.PIXELS_PER_VISUAL_METER,
	MoveState.CROUCH: GameConstants.SPEED_CROUCH * GameConstants.PIXELS_PER_VISUAL_METER,
	MoveState.SPRINT: GameConstants.SPEED_SPRINT * GameConstants.PIXELS_PER_VISUAL_METER,
}

# 各状态起步加速度（像素/秒²，L1-2 加速度 ×48）
const ACCEL_WALK := 3.0 * 48.0
const ACCEL_CROUCH := 2.0 * 48.0
const ACCEL_SPRINT := 6.0 * 48.0
const ACCEL_STOP := 8.0 * 48.0

# 各状态移动噪音半径（瓦片，L1-2 第六节）
var _noise_radius: Dictionary = {
	MoveState.IDLE: 0.0,
	MoveState.CROUCH: 0.75,
	MoveState.WALK: 1.5,
	MoveState.SPRINT: 3.0,
}

# 疲劳阈值（L1-2 第四节）
const FATIGUE_SPRINT_CUTOFF := 90.0
const FATIGUE_SPRINT_RELOCK := 70.0
const FATIGUE_SLOW_THRESHOLD := 70.0
const MIN_SPEED_RATIO := 0.2

# 相机缩放范围（L1-1 第七节）
const ZOOM_MIN := 0.5
const ZOOM_MAX := 2.0
const ZOOM_STEP := 0.1

# 视野光参数
const LIGHT_TEXTURE_SIZE: int = 256
const VISION_RADIUS_NIGHT := 200.0   # 约 4.2 瓦片
const VISION_RADIUS_DAY := 600.0     # 12.5 瓦片
const ENERGY_NIGHT := 1.0
# 预生成 7 档半视野角（对应全角 90°→40°），按真实人眼有效视野收窄
const FOV_STEPS := 7
const HALF_FOV_DEGREES: Array[float] = [45.0, 40.0, 35.0, 30.0, 25.0, 22.0, 20.0]
# 白天基准用最宽档（全角 90°），夜晚暗视觉管状化收窄到全角 60°
const DAY_BASE_FOV_INDEX := 0
const NIGHT_BASE_FOV_INDEX := 3
# 右键瞄准：半径放大、锥角收窄、移动减速
const AIM_RADIUS_MULT := 1.6
const AIM_FOV_OFFSET := 2
const AIM_SPEED_MULT := 0.5

var move_state: MoveState = MoveState.IDLE
var facing_angle: float = 0.0
var sprint_locked: bool = false
var _aiming: bool = false
var _vision_textures: Array = []

@onready var camera: Camera2D = $Camera2D
@onready var facing_indicator: Polygon2D = $FacingIndicator
@onready var vision_light: PointLight2D = $VisionLight

func _ready() -> void:
	camera.zoom = Vector2.ONE
	_setup_vision_light()

# ---- 视野光初始化 ----
func _setup_vision_light() -> void:
	# 加法模式：只提亮视野，不压暗视野外
	vision_light.blend_mode = Light2D.BLEND_MODE_ADD
	for i in range(FOV_STEPS):
		_vision_textures.append(_make_vision_texture(HALF_FOV_DEGREES[i]))

## 生成一张柔和扇形光纹理（中心 +X 为锥方向）
func _make_vision_texture(half_fov_deg: float) -> ImageTexture:
	var s: int = LIGHT_TEXTURE_SIZE
	var c: int = s / 2
	var img := Image.create(s, s, false, Image.FORMAT_RGBA8)
	var half_fov_rad: float = deg_to_rad(half_fov_deg)
	for y in range(s):
		for x in range(s):
			var dx: float = x - c
			var dy: float = y - c
			var rn: float = sqrt(dx * dx + dy * dy) / c
			var ang: float = atan2(dy, dx)
			var angle_mask: float = 1.0 - smoothstep(half_fov_rad, half_fov_rad + 0.12, abs(ang))
			var dist_mask: float = 1.0 - smoothstep(0.82, 1.0, rn)
			var a: float = clamp(angle_mask * dist_mask, 0.0, 1.0)
			img.set_pixel(x, y, Color(1.0, 1.0, 1.0, a))
	return ImageTexture.create_from_image(img)

func _input(event: InputEvent) -> void:
	# 滚轮缩放：0.5×—2×，只改变呈现，不改变判定
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_set_zoom(camera.zoom.x + ZOOM_STEP)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_set_zoom(camera.zoom.x - ZOOM_STEP)

func _set_zoom(value: float) -> void:
	var z: float = clamp(value, ZOOM_MIN, ZOOM_MAX)
	camera.zoom = Vector2(z, z)

func _physics_process(delta: float) -> void:
	var input_dir: Vector2 = Input.get_vector("move_left", "move_right", "move_up", "move_down")
	_aiming = Input.is_action_pressed("aim")
	_update_state(input_dir)
	_update_facing()
	_update_vision()
	_apply_movement(input_dir, delta)

# ---- 状态机 ----
func _update_state(input_dir: Vector2) -> void:
	# 冲刺锁定解除：疲劳降到 70 以下
	if sprint_locked and TimeManager.fatigue < FATIGUE_SPRINT_RELOCK:
		sprint_locked = false

	if input_dir == Vector2.ZERO:
		move_state = MoveState.IDLE
		return

	if Input.is_action_pressed("sprint") and _can_sprint():
		move_state = MoveState.SPRINT
	elif Input.is_action_pressed("crouch"):
		move_state = MoveState.CROUCH
	else:
		move_state = MoveState.WALK

	# 冲刺硬截止：疲劳达到 90，锁定并退回步行
	if move_state == MoveState.SPRINT and TimeManager.fatigue >= FATIGUE_SPRINT_CUTOFF:
		sprint_locked = true
		move_state = MoveState.WALK

func _can_sprint() -> bool:
	# L1-2 4.1 冲刺准入：当前接疲劳与锁定，其余为预留接口
	if sprint_locked or TimeManager.fatigue >= FATIGUE_SPRINT_CUTOFF:
		return false
	if _has_leg_injury() or _is_overloaded() or _is_in_hardlock():
		return false
	return true

# ---- 鼠标朝向（独立于移动方向）----
func _update_facing() -> void:
	var target: Vector2 = get_global_mouse_position() - global_position
	if target.length() > 1.0:
		facing_angle = target.angle()
	facing_indicator.rotation = facing_angle

# ---- 视野光：朝向 + 昼夜参数 ----
func _update_vision() -> void:
	vision_light.rotation = facing_angle
	var day_factor: float = _daylight_factor(_current_hour_float())
	var radius: float = lerp(VISION_RADIUS_NIGHT, VISION_RADIUS_DAY, day_factor)
	if _aiming:
		radius *= AIM_RADIUS_MULT
	# 纹理世界直径 = 2 × 半径
	vision_light.texture_scale = (radius * 2.0) / LIGHT_TEXTURE_SIZE
	# 白天环境光充足，视野光归零；越暗光越强
	vision_light.energy = ENERGY_NIGHT * (1.0 - day_factor)
	# 白天宽、夜晚窄（暗视觉管状化），瞄准再收窄
	var base_index: int = round(lerp(NIGHT_BASE_FOV_INDEX, DAY_BASE_FOV_INDEX, day_factor))
	var tex_index: int = base_index
	if _aiming:
		tex_index = min(base_index + AIM_FOV_OFFSET, FOV_STEPS - 1)
	vision_light.texture = _vision_textures[tex_index]

func _current_hour_float() -> float:
	var day_seconds: float = fmod(TimeManager.elapsed_seconds, GameConstants.SECONDS_PER_GAME_DAY)
	return day_seconds / 3600.0

## 环境日光系数 0（深夜）—1（白昼），按小时分段平滑
func _daylight_factor(h: float) -> float:
	if h < 6.0 or h >= 18.0:
		return 0.0
	if h < 8.0:
		return (h - 6.0) / 2.0
	if h < 16.0:
		return 1.0
	return 1.0 - (h - 16.0) / 2.0

# ---- 速度结算与平滑 ----
func _apply_movement(input_dir: Vector2, delta: float) -> void:
	var modifier: float = _body_modifier()
	var base_speed: float = _base_speeds[move_state]
	var target_speed: float = max(base_speed * modifier, base_speed * MIN_SPEED_RATIO)
	if _aiming:
		target_speed *= AIM_SPEED_MULT
	var target_velocity: Vector2 = input_dir * target_speed
	var accel: float = _current_accel(input_dir)
	velocity = velocity.move_toward(target_velocity, accel * delta)
	move_and_slide()

func _current_accel(input_dir: Vector2) -> float:
	if input_dir == Vector2.ZERO:
		return ACCEL_STOP
	match move_state:
		MoveState.SPRINT:
			return ACCEL_SPRINT
		MoveState.CROUCH:
			return ACCEL_CROUCH
		_:
			return ACCEL_WALK

func _body_modifier() -> float:
	# L1-2 3.2 各修正乘法叠加；当前接疲劳减速，其余预留
	var m: float = 1.0
	if TimeManager.fatigue >= FATIGUE_SLOW_THRESHOLD:
		m *= 0.85
	return m

# ---- 预留接口：后续身体/负重/夺控系统接入 ----
func _has_leg_injury() -> bool:
	return false

func _is_overloaded() -> bool:
	return false

func _is_in_hardlock() -> bool:
	return false

# ---- 供感知系统读取 ----
func get_noise_radius() -> float:
	return _noise_radius[move_state]

func get_facing_angle() -> float:
	return facing_angle
