extends CharacterBody2D

## 玩家角色：移动四态状态机、鼠标朝向、移动噪音、身体修正与视野光。
## 依据 L1-1 空间基准、L1-2 移动潜行规范与 L4-2 昼夜光照。

enum MoveState { IDLE, WALK, CROUCH, SPRINT }
enum ControlOverride { NONE, STUN, KNOCKDOWN, BLEED_PRESS, PANIC_FLEE }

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
# 改变移动方向时，速度方向的插值时间（L1-2 2.2：0.1—0.2 秒）
const DIRECTION_CHANGE_TIME := 0.15
# 速度低于该值视为静止：起步/停顿直接采用新方向，且停止输出移动噪音
const ACTUALLY_MOVING_SPEED := 1.0
# 冲刺中目标方向与当前移动方向夹角超过 90° 视为反向，先减速到零再加速
const SPRINT_REVERSE_DOT := 0.0
# L3 感知接口 IF-E3：潜行时的低可探测系数（L3-1：潜行修正 ×0.5）
const STEALTH_DETECTION_MULT := 0.5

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
# L1-2 负重 / 地形移速与噪音修正
const CARRY_MULT_1 := 0.85
const CARRY_MULT_2 := 0.70
const CARRY_SLOW_1 := 1.0
const CARRY_SLOW_2 := 1.1
const CARRY_SPRINT_BLOCK := 1.25
const SWAMP_MOVE_MULT := 0.70
const NOISE_OVERWEIGHT_MULT := 1.25

# 相机缩放范围（L1-1 第七节）
const ZOOM_MIN := 0.5
const ZOOM_MAX := 2.0
const ZOOM_STEP := 0.1
const DEFAULT_CAMERA_ZOOM := 0.9

# 视野光参数
const LIGHT_TEXTURE_SIZE: int = 256
const VISION_RADIUS_NIGHT := 200.0   # 约 4.2 瓦片
const VISION_RADIUS_NIGHT_NO_LIGHT := 80.0  # 夜间无光源：仅能看清身边很近
const VISION_RADIUS_DAY := 600.0     # 12.5 瓦片
const ENERGY_NIGHT := 1.0
# 预生成 7 档半视野角（对应全角 90°→40°），按真实人眼有效视野收窄
const FOV_STEPS := 7
const HALF_FOV_DEGREES: Array[float] = [45.0, 40.0, 35.0, 30.0, 25.0, 22.0, 20.0]
# 白天基准用最宽档（全角 90°），夜晚暗视觉管状化收窄到全角 60°
const DAY_BASE_FOV_INDEX := 0
const NIGHT_BASE_FOV_INDEX := 3
const NIGHT_NO_LIGHT_FOV_INDEX := 5  # 无光源时夜间锥角收得更窄
const CARRIED_LIGHT_ENERGY := 0.55
const CARRIED_LIGHT_TEXTURE_SIZE := 256
const CARRIED_LIGHT_SCALE := 1.35
# 右键瞄准：半径放大、锥角收窄、移动减速
const AIM_RADIUS_MULT := 8.0
const AIM_HALF_FOV_DEGREES := 6.0
const AIM_VISION_BLEND_SPEED := 3.0
const AIM_SPEED_MULT := 0.5
const AIM_CAMERA_EDGE_MARGIN := 100.0
const AIM_CAMERA_MAX_OFFSET := Vector2(3200.0, 1400.0)
const AIM_CAMERA_PAN_SPEED := 1400.0
const AIM_CAMERA_RETURN_SPEED := 2200.0

# ---- 枪械/刺刀（W01 + C01）----
const COMBAT_FX := preload("res://modules/combat/combat_fx.gd")
const WEAPON_MOVE_SPREAD_DEG := 2.4
const WEAPON_MOVE_REF_SPEED := GameConstants.SPEED_WALK * GameConstants.PIXELS_PER_VISUAL_METER
const WEAPON_MOVE_SPREAD_CLAMP := 1.8
const WEAPON_AIM_SPREAD_MULT := 0.65
const WEAPON_CROUCH_SPREAD_MULT := 0.75
const WEAPON_RECOIL_SPREAD_DEG := 2.5
const WEAPON_RECOIL_RECOVERY := 7.0
const WEAPON_SPREAD_RECOVERY := 8.0
const WEAPON_DEFAULT_RELOAD_SECONDS := 8.0
const WEAPON_DEFAULT_RANGE_PX := 1200.0
const WEAPON_RANGE_COMPRESSION := 0.17
const WEAPON_DISTANCE_MAX_SPREAD_MULT := 2.0
const WEAPON_DISTANCE_MAX_DAMAGE_MULT := 0.5
const WEAPON_TURN_SPREAD_DEG := 2.0
const WEAPON_TURN_LAG_REF_DEG := 25.0
const WEAPON_MUZZLE_OFFSET := 24.0
const WEAPON_SHOT_COOLDOWN := 0.12
const WEAPON_NOISE_DECAY := 1.5
const WEAPON_STRESS_BURST_RELOAD_BONUS := 2.5
const WEAPON_RELOAD_FAILURE_PENALTY_MIN := 1.0
const WEAPON_RELOAD_FAILURE_PENALTY_MAX := 3.0
const WEAPON_RELOAD_MIN_SECONDS := 2.0
const BAYONET_HELD_REACH_M := 1.25
const BAYONET_ATTACHED_REACH_M := 2.0
const MELEE_SLASH_ARC_RAD := 0.65
const MELEE_PANIC_THRUST_JITTER_DEG := 8.0
const MELEE_PANIC_SLASH_JITTER_DEG := 3.0
const MELEE_PANIC_COOLDOWN_PENALTY := 0.20
const MELEE_PANIC_DAMAGE_PENALTY := 0.10
const GUARD_PARRY_WINDOW_SECONDS := 0.25
const GUARD_FRONT_HALF_ANGLE_RAD := 1.5708
const GUARD_PANIC_WINDOW_FACTOR := 0.5
const GUARD_PANIC_BLOCK_PENALTY := 0.5
const PLAYER_EXPOSED_Z := 4095
const MELEE_THRUST_ARC_RAD := 0.12
const MELEE_DEFAULT_COOLDOWN := 0.5
const AIM_LAG_TAU_WEIGHT := 0.02
const AIM_LAG_TAU_HANDLING := 0.008
const AIM_LAG_TAU_BASE := 0.07
const AIM_LAG_TAU_MIN := 0.07
const AIM_LAG_TAU_MAX := 0.35
const BODY_TURN_TAU_MULT := 0.55

var move_state: MoveState = MoveState.IDLE
var facing_angle: float = 0.0
var sprint_locked: bool = false
var has_light: bool = true   # 调试占位：后续接物品/携带系统
var control_override: int = ControlOverride.NONE
var _override_remaining: float = 0.0
var _panic_direction: Vector2 = Vector2.RIGHT
var _aiming: bool = false
var _guard_active: bool = false
var _guard_started_msec: int = 0
var _move_dir: Vector2 = Vector2.RIGHT
var _move_dir_target: Vector2 = Vector2.RIGHT
var _dir_turn_from: Vector2 = Vector2.RIGHT
var _dir_turn_to: Vector2 = Vector2.RIGHT
var _dir_turn_elapsed: float = 0.0
var _dir_turning: bool = false
var _sprint_reversing: bool = false
var _vision_textures: Array = []
var _current_tex_index: int = 0
var _current_radius: float = VISION_RADIUS_NIGHT
var _carried_light: PointLight2D
var _active_weapon_slot: String = ""
var _active_weapon_item_id: String = ""
var _active_weapon_is_firearm: bool = false
var _active_weapon_is_melee: bool = false
var _active_weapon_weight_kg: float = 0.0
var _active_weapon_handling: float = 5.0
var _reload_active: bool = false
var _reload_progress: float = 0.0
var _reload_total: float = 0.0
var _reload_interrupted: bool = false
var _reload_failure_penalty: float = 0.0
var _reload_burst_roll_done: bool = false
var _reload_slot: String = ""
var _reload_item_id: String = ""
var _spread_current_deg: float = 0.0
var _recoil_spread_deg: float = 0.0
var _fire_cooldown: float = 0.0
var _melee_cooldown: float = 0.0
var _request_fire: bool = false
var _request_reload: bool = false
var _request_switch: bool = false
var _request_melee: bool = false
var _request_toggle_bayonet: bool = false
var _request_toggle_melee_mode: bool = false
var _camera_kick: Vector2 = Vector2.ZERO
var _gun_noise_pulse: float = 0.0
var _weapon_base_spread_deg: float = 2.0
var _weapon_damage: float = 85.0
var _weapon_damage_type: String = "bullet"
var _weapon_reload_seconds: float = 8.0
var _weapon_range_px: float = 1200.0
var _weapon_near_range_m: float = 80.0
var _weapon_effective_range_m: float = 200.0
var _weapon_max_range_m: float = 500.0
var _weapon_noise: float = 18.0
var _aim_point_world: Vector2 = Vector2.ZERO
var _aim_point_initialized: bool = false
var _aim_lag_tau: float = 0.16
var _body_turn_tau: float = 0.09
var _aim_vision_blend: float = 0.0
var _aim_camera_offset: Vector2 = Vector2.ZERO
var _bayonet_mode: bool = false
var _melee_mode: String = "thrust"
var _active_melee_modes: Array = []
var _current_half_fov: float = HALF_FOV_DEGREES[0]

@onready var camera: Camera2D = $Camera2D
@onready var facing_indicator: Polygon2D = $FacingIndicator
@onready var vision_light: PointLight2D = $VisionLight
@onready var actor_body: Node2D = $ActorBody

func _ready() -> void:
	add_to_group("player")
	camera.zoom = Vector2(DEFAULT_CAMERA_ZOOM, DEFAULT_CAMERA_ZOOM)
	_setup_vision_light()
	_setup_carried_light()
	_refresh_active_weapon()
	_aim_point_world = get_global_mouse_position()
	_aim_point_initialized = true
	var initial_dir: Vector2 = _aim_point_world - global_position
	if initial_dir.length() > 1.0:
		facing_angle = initial_dir.angle()
		facing_indicator.rotation = facing_angle

func _process(_delta: float) -> void:
	# 固定斜俯视：按 Y 轴深度排序，避免站在建筑/树后被错误遮挡
	# 玩家必须始终高于 VisionFilter，避免角色本体被夜间/锥外后处理压成阴影。
	z_index = PLAYER_EXPOSED_Z

# ---- 视野光初始化 ----
func _setup_vision_light() -> void:
	# 加法模式：只提亮视野，不压暗视野外
	vision_light.blend_mode = Light2D.BLEND_MODE_ADD
	for i in range(FOV_STEPS):
		_vision_textures.append(_make_vision_texture(HALF_FOV_DEGREES[i]))

## 玩家自身携带的光源（调试占位：L 键切换是否持有）
func _setup_carried_light() -> void:
	_carried_light = PointLight2D.new()
	_carried_light.name = "CarriedLight"
	_carried_light.blend_mode = Light2D.BLEND_MODE_ADD
	_carried_light.color = Color(1.0, 0.84, 0.56)
	_carried_light.texture = _make_radial_light_texture()
	_carried_light.texture_scale = CARRIED_LIGHT_SCALE
	_carried_light.shadow_enabled = false
	add_child(_carried_light)
	_update_carried_light()

func _make_radial_light_texture() -> GradientTexture2D:
	var grad := Gradient.new()
	grad.set_color(0, Color(1, 1, 1, 1))
	grad.set_color(1, Color(1, 1, 1, 0))
	grad.add_point(0.4, Color(1, 1, 1, 0.7))
	var tex := GradientTexture2D.new()
	tex.gradient = grad
	tex.width = CARRIED_LIGHT_TEXTURE_SIZE
	tex.height = CARRIED_LIGHT_TEXTURE_SIZE
	tex.fill = 1
	tex.fill_from = Vector2(0.5, 0.5)
	tex.fill_to = Vector2(1.0, 0.5)
	return tex

func _update_carried_light() -> void:
	if _carried_light:
		var day_factor: float = _daylight_factor(_current_hour_float())
		var dark_factor: float = clamp(1.0 - day_factor, 0.0, 1.0)
		_carried_light.energy = CARRIED_LIGHT_ENERGY * dark_factor if has_light else 0.0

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
	# 调试：L 键切换是否携带光源
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_L:
		has_light = not has_light
		_update_carried_light()
	# 滚轮缩放：0.5×—2×，只改变呈现，不改变判定
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_set_zoom(camera.zoom.x + ZOOM_STEP)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_set_zoom(camera.zoom.x - ZOOM_STEP)

func _set_zoom(value: float) -> void:
	var z: float = clamp(value, ZOOM_MIN, ZOOM_MAX)
	camera.zoom = Vector2(z, z)

func _can_use_weapons() -> bool:
	return control_override == ControlOverride.NONE and not BodyManager.is_unconscious()

func _unhandled_input(event: InputEvent) -> void:
	if get_tree().paused:
		return
	if not _can_use_weapons():
		return
	_refresh_active_weapon()
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
		if _is_current_melee_mode():
			_request_melee = true
			get_viewport().set_input_as_handled()
		elif _active_weapon_is_firearm and Input.is_action_pressed("aim"):
			_request_fire = true
			get_viewport().set_input_as_handled()
		return
	if event is InputEventKey and event.pressed and not event.echo:
		var key: int = event.physical_keycode if event.physical_keycode != 0 else event.keycode
		match key:
			KEY_Q:
				_request_switch = true
				get_viewport().set_input_as_handled()
			KEY_R:
				_request_reload = true
				get_viewport().set_input_as_handled()
			KEY_F:
				if InventoryManager.is_bayonet_attached() or InventoryManager.is_bayonet_item(InventoryManager.get_secondary_weapon_item_id()):
					_request_toggle_bayonet = true
					get_viewport().set_input_as_handled()
			KEY_X:
				if _active_weapon_is_melee and _active_melee_modes.size() > 1:
					_request_toggle_melee_mode = true
					get_viewport().set_input_as_handled()

# ---- L1-2 外部控制覆盖接口 ----
func apply_stun(duration: float) -> void:
	_set_control_override(ControlOverride.STUN, duration)

func apply_knockdown(duration: float) -> void:
	_set_control_override(ControlOverride.KNOCKDOWN, duration)

func apply_panic_flee(direction: Vector2, duration: float) -> void:
	if direction.length() > 0.01:
		_panic_direction = direction.normalized()
	_set_control_override(ControlOverride.PANIC_FLEE, duration)

func set_bleed_press_active(active: bool) -> void:
	if active:
		_set_control_override(ControlOverride.BLEED_PRESS, -1.0)
	elif control_override == ControlOverride.BLEED_PRESS:
		control_override = ControlOverride.NONE
		_override_remaining = 0.0

func clear_control_override() -> void:
	control_override = ControlOverride.NONE
	_override_remaining = 0.0

func is_control_overridden() -> bool:
	return control_override != ControlOverride.NONE

func _control_priority(mode: int) -> int:
	match mode:
		ControlOverride.STUN, ControlOverride.KNOCKDOWN, ControlOverride.BLEED_PRESS:
			return 3
		ControlOverride.PANIC_FLEE:
			return 2
		_:
			return 0

func _set_control_override(mode: int, duration: float) -> void:
	if control_override != ControlOverride.NONE and _override_remaining > 0.0:
		if _control_priority(mode) < _control_priority(control_override):
			return
	control_override = mode
	_override_remaining = duration

func _tick_control_override(delta: float) -> void:
	if control_override == ControlOverride.NONE:
		return
	if _override_remaining > 0.0:
		_override_remaining -= delta
		if _override_remaining <= 0.0:
			control_override = ControlOverride.NONE
			_override_remaining = 0.0

func _physics_process(delta: float) -> void:
	var input_dir: Vector2 = Input.get_vector("move_left", "move_right", "move_up", "move_down")
	_tick_control_override(delta)
	_refresh_active_weapon()
	if _bayonet_mode and not InventoryManager.is_bayonet_attached():
		_bayonet_mode = false
	_aiming = Input.is_action_pressed("aim") and _can_use_weapons() and has_active_weapon()
	_update_guard_state()
	_update_aim_point(delta)
	# 外部控制：硬直/倒地/流血按压期间玩家失去输入，速度立即归零
	var hard_stopped: bool = (
		BodyManager.is_unconscious()
		or control_override == ControlOverride.STUN
		or control_override == ControlOverride.KNOCKDOWN
		or control_override == ControlOverride.BLEED_PRESS
	)
	if hard_stopped:
		move_state = MoveState.IDLE
		velocity = Vector2.ZERO
		_aiming = false
		_guard_active = false
		_sprint_reversing = false
		_dir_turning = false
		_update_facing(delta)
		_update_vision(delta)
		_sync_body_activity()
		_sync_body_visual(false)
		BodyManager.set_moving(false)
		_clear_weapon_requests()
		_update_aim_camera(delta)
		_update_camera_kick(delta)
		return
	if control_override == ControlOverride.PANIC_FLEE:
		input_dir = _panic_direction
		_aiming = false
		_guard_active = false
		move_state = MoveState.SPRINT  # 恐慌逃跑：自动冲刺，方向由系统决定
		facing_angle = _panic_direction.angle()
		facing_indicator.rotation = facing_angle
	else:
		_update_state(input_dir)
		_update_facing(delta)
	_update_vision(delta)
	_apply_movement(input_dir, delta)
	_sync_body_activity()
	var is_moving: bool = input_dir != Vector2.ZERO and velocity.length() > 1.0
	_sync_body_visual(is_moving)
	BodyManager.set_moving(is_moving)
	_update_combat_state(delta)
	_process_weapon_requests()

# ---- 武器、枪械与刺刀 ----
func _refresh_active_weapon() -> void:
	var new_slot: String = InventoryManager.get_active_weapon_slot()
	var new_item: String = InventoryManager.get_active_weapon_item_id()
	if new_slot == _active_weapon_slot and new_item == _active_weapon_item_id:
		return
	_active_weapon_slot = new_slot
	_active_weapon_item_id = new_item
	_bayonet_mode = false
	_active_weapon_is_firearm = InventoryManager.is_firearm_item(new_item)
	_active_weapon_is_melee = InventoryManager.is_melee_item(new_item)
	_fire_cooldown = 0.0
	_melee_cooldown = 0.0
	if (_reload_active or _reload_interrupted) and (_reload_slot != new_slot or _reload_item_id != new_item):
		_reset_reload_state()
	_active_melee_modes = []
	if new_item == "":
		_active_weapon_weight_kg = 0.0
		_active_weapon_handling = 5.0
		_spread_current_deg = 0.0
		_recoil_spread_deg = 0.0
		_update_aim_lag_profile()
		return
	var item: Dictionary = ItemDB.get_item(new_item)
	var stats: Dictionary = item.get("stats", {})
	_active_weapon_weight_kg = float(item.get("weight", 0.0))
	_active_weapon_handling = float(stats.get("handling", 5.0))
	if _active_weapon_is_firearm:
		_weapon_base_spread_deg = maxf(0.1, _first_number(stats.get("dispersion", 2.0)))
		_weapon_damage = maxf(1.0, _first_number(stats.get("damage", 85.0)))
		_weapon_damage_type = String(stats.get("damage_type", "bullet"))
		_weapon_reload_seconds = maxf(0.1, _first_number(stats.get("single_reload_seconds", WEAPON_DEFAULT_RELOAD_SECONDS)))
		_parse_weapon_ranges(String(stats.get("range_m", "")))
		_weapon_range_px = maxf(100.0, _weapon_max_range_m * GameConstants.PIXELS_PER_VISUAL_METER)
		_weapon_noise = maxf(0.0, _first_number(stats.get("noise", 18.0)))
		_spread_current_deg = _weapon_base_spread_deg
	else:
		_active_melee_modes = InventoryManager.get_melee_modes(new_item)
		_melee_mode = String(_active_melee_modes[0]) if not _active_melee_modes.is_empty() else "slash"
		_spread_current_deg = 0.0
		_recoil_spread_deg = 0.0
	_update_aim_lag_profile()

func _first_number(value) -> float:
	if typeof(value) == TYPE_INT or typeof(value) == TYPE_FLOAT:
		return float(value)
	var regex := RegEx.new()
	regex.compile("-?\\d+(?:\\.\\d+)?")
	var found := regex.search(String(value))
	if found == null:
		return 0.0
	return float(found.get_string())

func _range_max_value(text: String) -> float:
	var result := 0.0
	for part in text.split("/"):
		result = maxf(result, _first_number(part))
	return result

func _parse_weapon_ranges(text: String) -> void:
	var values: Array = []
	for part in text.split("/"):
		values.append(_first_number(part))
	if values.is_empty():
		_weapon_near_range_m = 80.0 * WEAPON_RANGE_COMPRESSION
		_weapon_effective_range_m = 200.0 * WEAPON_RANGE_COMPRESSION
		_weapon_max_range_m = 500.0 * WEAPON_RANGE_COMPRESSION
		return
	_weapon_near_range_m = maxf(1.0, float(values[0])) * WEAPON_RANGE_COMPRESSION
	_weapon_effective_range_m = maxf(
		_weapon_near_range_m,
		(float(values[1]) if values.size() > 1 else float(values[0])) * WEAPON_RANGE_COMPRESSION)
	_weapon_max_range_m = maxf(
		_weapon_effective_range_m,
		(float(values[2]) if values.size() > 2 else (float(values[1]) if values.size() > 1 else float(values[0]))) * WEAPON_RANGE_COMPRESSION)

func _update_aim_lag_profile() -> void:
	_aim_lag_tau = clampf(
		AIM_LAG_TAU_BASE + _active_weapon_weight_kg * AIM_LAG_TAU_WEIGHT \
		+ (10.0 - _active_weapon_handling) * AIM_LAG_TAU_HANDLING,
		AIM_LAG_TAU_MIN, AIM_LAG_TAU_MAX)
	_body_turn_tau = maxf(0.04, _aim_lag_tau * BODY_TURN_TAU_MULT)

func _clear_weapon_requests() -> void:
	_request_fire = false
	_request_reload = false
	_request_switch = false
	_request_melee = false
	_request_toggle_bayonet = false
	_request_toggle_melee_mode = false

func _update_camera_kick(delta: float) -> void:
	_camera_kick = _camera_kick.move_toward(Vector2.ZERO, 12.0 * delta)
	if camera != null:
		camera.offset = _camera_kick + _aim_camera_offset

func _update_aim_camera(delta: float) -> void:
	if _aiming:
		# 瞄准时，鼠标到画面边缘会持续推进镜头；离开边缘则停在当前偏移，
		# 这样玩家可以先拖出远处画面，再把鼠标移回靶心，而不会立刻弹回。
		var vp_size: Vector2 = get_viewport().get_visible_rect().size
		var mouse_pos: Vector2 = get_viewport().get_mouse_position()
		var margin: float = minf(AIM_CAMERA_EDGE_MARGIN, minf(vp_size.x, vp_size.y) * 0.25)
		var fx: float = 0.0
		var fy: float = 0.0
		if mouse_pos.x < margin:
			fx = -clampf((margin - mouse_pos.x) / maxf(margin, 0.001), 0.0, 1.0)
		elif mouse_pos.x > vp_size.x - margin:
			fx = clampf((mouse_pos.x - (vp_size.x - margin)) / maxf(margin, 0.001), 0.0, 1.0)
		if mouse_pos.y < margin:
			fy = -clampf((margin - mouse_pos.y) / maxf(margin, 0.001), 0.0, 1.0)
		elif mouse_pos.y > vp_size.y - margin:
			fy = clampf((mouse_pos.y - (vp_size.y - margin)) / maxf(margin, 0.001), 0.0, 1.0)
		_aim_camera_offset.x = clampf(_aim_camera_offset.x + fx * AIM_CAMERA_PAN_SPEED * delta, -AIM_CAMERA_MAX_OFFSET.x, AIM_CAMERA_MAX_OFFSET.x)
		_aim_camera_offset.y = clampf(_aim_camera_offset.y + fy * AIM_CAMERA_PAN_SPEED * delta, -AIM_CAMERA_MAX_OFFSET.y, AIM_CAMERA_MAX_OFFSET.y)
	else:
		_aim_camera_offset = _aim_camera_offset.move_toward(Vector2.ZERO, AIM_CAMERA_RETURN_SPEED * delta)

func _update_combat_state(delta: float) -> void:
	_fire_cooldown = maxf(0.0, _fire_cooldown - delta)
	_melee_cooldown = maxf(0.0, _melee_cooldown - delta)
	_gun_noise_pulse = maxf(0.0, _gun_noise_pulse - delta)
	_recoil_spread_deg = maxf(0.0, _recoil_spread_deg - WEAPON_RECOIL_RECOVERY * delta)
	_update_aim_camera(delta)
	_update_camera_kick(delta)
	_update_reload(delta)
	if _active_weapon_is_firearm:
		var speed_ratio: float = clampf(velocity.length() / WEAPON_MOVE_REF_SPEED, 0.0, WEAPON_MOVE_SPREAD_CLAMP)
		var move_spread: float = speed_ratio * WEAPON_MOVE_SPREAD_DEG
		if move_state == MoveState.CROUCH:
			move_spread *= WEAPON_CROUCH_SPREAD_MULT
		if _aiming:
			move_spread *= WEAPON_AIM_SPREAD_MULT
		var condition_spread: float = BodyManager.get_aim_spread_penalty_deg()
		var turn_spread: float = _get_turn_spread_deg()
		var target: float = _weapon_base_spread_deg + move_spread + _recoil_spread_deg + condition_spread + turn_spread
		target *= _get_distance_spread_multiplier()
		_spread_current_deg = lerpf(_spread_current_deg, target, 1.0 - exp(-WEAPON_SPREAD_RECOVERY * delta))
	else:
		_spread_current_deg = 0.0

func _get_turn_spread_deg() -> float:
	var mouse_vec: Vector2 = get_global_mouse_position() - global_position
	var aim_vec: Vector2 = _aim_point_world - global_position
	if mouse_vec.length() <= 1.0 or aim_vec.length() <= 1.0:
		return 0.0
	var lag_deg: float = absf(rad_to_deg(angle_difference(mouse_vec.angle(), aim_vec.angle())))
	return WEAPON_TURN_SPREAD_DEG * clampf(lag_deg / WEAPON_TURN_LAG_REF_DEG, 0.0, 1.0)

func _get_aim_distance_m() -> float:
	return _aim_point_world.distance_to(global_position) / GameConstants.PIXELS_PER_VISUAL_METER

func _get_distance_spread_multiplier() -> float:
	var dist_m: float = _get_aim_distance_m()
	if dist_m <= _weapon_effective_range_m:
		return 1.0
	var span: float = maxf(0.001, _weapon_max_range_m - _weapon_effective_range_m)
	var t: float = clampf((dist_m - _weapon_effective_range_m) / span, 0.0, 1.0)
	return lerpf(1.0, WEAPON_DISTANCE_MAX_SPREAD_MULT, t)

func _get_distance_damage_multiplier(dist_m: float) -> float:
	if dist_m <= _weapon_effective_range_m:
		return 1.0
	var span: float = maxf(0.001, _weapon_max_range_m - _weapon_effective_range_m)
	var t: float = clampf((dist_m - _weapon_effective_range_m) / span, 0.0, 1.0)
	return lerpf(1.0, WEAPON_DISTANCE_MAX_DAMAGE_MULT, t)

func _compute_reload_total_seconds() -> float:
	var total: float = maxf(0.1, _weapon_reload_seconds) * BodyManager.get_reload_condition_multiplier()
	if BodyManager.is_stress_burst_active():
		total -= WEAPON_STRESS_BURST_RELOAD_BONUS
	total += _reload_failure_penalty
	return clampf(total, WEAPON_RELOAD_MIN_SECONDS, 30.0)

func _reset_reload_state() -> void:
	_reload_active = false
	_reload_interrupted = false
	_reload_progress = 0.0
	_reload_total = 0.0
	_reload_failure_penalty = 0.0
	_reload_burst_roll_done = false
	_reload_slot = ""
	_reload_item_id = ""

func _update_reload(delta: float) -> void:
	if _reload_active:
		if _reload_slot != _active_weapon_slot or _reload_item_id != _active_weapon_item_id:
			_reset_reload_state()
			return
		if BodyManager.should_panic_interrupt_reload():
			_interrupt_reload_by_panic()
			return
		if BodyManager.is_stress_burst_active() and not _reload_burst_roll_done:
			_roll_stress_burst_reload_failure()
		_reload_total = _compute_reload_total_seconds()
		_reload_progress = clampf(_reload_progress + delta / maxf(_reload_total, 0.1), 0.0, 1.0)
		if _reload_progress >= 1.0:
			_finish_reload()
	elif _reload_interrupted:
		if _reload_slot != _active_weapon_slot or _reload_item_id != _active_weapon_item_id:
			_reset_reload_state()

func _roll_stress_burst_reload_failure() -> void:
	_reload_burst_roll_done = true
	var chance: float = BodyManager.get_reload_failure_chance()
	if chance <= 0.0:
		return
	if randf() > chance:
		return
	_reload_failure_penalty = randf_range(WEAPON_RELOAD_FAILURE_PENALTY_MIN, WEAPON_RELOAD_FAILURE_PENALTY_MAX)
	EventBus.hud_message.emit("应激下装填失手，额外延长 %.1f 秒。" % _reload_failure_penalty, "warning")

func _interrupt_reload_by_panic() -> void:
	if not _reload_active:
		return
	_reload_active = false
	_reload_interrupted = true
	EventBus.hud_message.emit("恐慌中断装填（进度保留，按 R 继续；定装弹不退还）。", "warning")

func _process_weapon_requests() -> void:
	if _active_weapon_item_id == "":
		_clear_weapon_requests()
		return
	if _request_switch:
		_request_switch = false
		if not _reload_active:
			InventoryManager.cycle_active_weapon()
			_refresh_active_weapon()
	if _request_reload:
		_request_reload = false
		_try_start_reload()
	if _request_fire:
		_request_fire = false
		if _is_current_melee_mode():
			_try_melee()
		elif _active_weapon_is_firearm:
			_try_fire()
	if _request_melee:
		_request_melee = false
		if _is_current_melee_mode():
			_try_melee()
	if _request_toggle_bayonet:
		_request_toggle_bayonet = false
		_toggle_bayonet_mode()
	if _request_toggle_melee_mode:
		_request_toggle_melee_mode = false
		_toggle_melee_mode()

func _try_start_reload() -> void:
	if not _active_weapon_is_firearm or _reload_active:
		return
	if InventoryManager.get_weapon_loaded(_active_weapon_slot):
		return
	if BodyManager.should_panic_interrupt_reload():
		EventBus.hud_message.emit("恐慌过高且敌人逼近，无法开始/继续装填。", "warning")
		return
	var resuming: bool = _reload_interrupted \
		and _reload_slot == _active_weapon_slot and _reload_item_id == _active_weapon_item_id \
		and _reload_progress > 0.0
	if not resuming:
		if InventoryManager.get_item_count("D05") <= 0:
			EventBus.hud_message.emit("没有可用的法制纸包定装弹（D05）。", "warning")
			return
		if InventoryManager.remove_item("D05", 1) <= 0:
			EventBus.hud_message.emit("装填失败：定装弹不可用。", "warning")
			return
		_reload_slot = _active_weapon_slot
		_reload_item_id = _active_weapon_item_id
		_reload_progress = 0.0
		_reload_failure_penalty = 0.0
		_reload_burst_roll_done = false
	_reload_interrupted = false
	_reload_active = true
	_reload_total = _compute_reload_total_seconds()
	if BodyManager.is_stress_burst_active() and not _reload_burst_roll_done:
		_roll_stress_burst_reload_failure()
		_reload_total = _compute_reload_total_seconds()
	EventBus.hud_message.emit(("继续装填，预计 %.1f 秒（可移动）。" if resuming else "开始装填，预计 %.1f 秒（可移动）。") % _reload_total, "info")

func _finish_reload() -> void:
	if InventoryManager.get_equipment_slot(_reload_slot).get("id", "") == _reload_item_id:
		InventoryManager.set_weapon_loaded(_reload_slot, true)
	_reset_reload_state()
	EventBus.hud_message.emit("装填完成。", "success")

func _aim_direction() -> Vector2:
	var target: Vector2 = _aim_point_world - global_position
	if target.length() > 1.0:
		return target.normalized()
	return Vector2.from_angle(facing_angle)

func _try_fire() -> void:
	if not _active_weapon_is_firearm or _bayonet_mode or not _aiming or _reload_active or _reload_interrupted or _fire_cooldown > 0.0:
		return
	if not InventoryManager.get_weapon_loaded(_active_weapon_slot):
		EventBus.hud_message.emit("枪膛是空的，按 R 装填。", "warning")
		return
	var aim_dir := _aim_direction()
	var spread_deg: float = clampf(_spread_current_deg, 0.1, 60.0)
	var shot_dir: Vector2 = aim_dir.rotated(deg_to_rad(randf_range(-spread_deg, spread_deg)))
	var muzzle: Vector2 = global_position + shot_dir * WEAPON_MUZZLE_OFFSET
	var max_end: Vector2 = muzzle + shot_dir * _weapon_range_px
	var space := get_world_2d().direct_space_state
	var query := PhysicsRayQueryParameters2D.create(muzzle, max_end, 3, [get_rid()])
	var hit: Dictionary = space.intersect_ray(query)
	var end_pos: Vector2 = max_end
	if not hit.is_empty():
		end_pos = hit.get("position", max_end)
		var collider = hit.get("collider")
		if collider != null and collider.has_method("apply_damage"):
			var hit_distance_m: float = muzzle.distance_to(end_pos) / GameConstants.PIXELS_PER_VISUAL_METER
			var damage: float = _weapon_damage * _get_distance_damage_multiplier(hit_distance_m)
			collider.call("apply_damage", damage, _weapon_damage_type)
		_spawn_impact_fx(end_pos)
	InventoryManager.set_weapon_loaded(_active_weapon_slot, false)
	_spawn_muzzle_fx(muzzle, shot_dir)
	_spawn_tracer_fx(muzzle, end_pos)
	_recoil_spread_deg += WEAPON_RECOIL_SPREAD_DEG
	_camera_kick = -shot_dir * 3.0
	_fire_cooldown = WEAPON_SHOT_COOLDOWN
	if _weapon_noise > 0.0:
		_gun_noise_pulse = _weapon_noise

func _try_melee() -> void:
	if _melee_cooldown > 0.0:
		return
	var item_id: String = ""
	var attached: bool = false
	var mode: String = _melee_mode
	if is_bayonet_mode():
		item_id = InventoryManager.get_attached_bayonet_item_id()
		attached = true
		mode = "thrust"
	elif _active_weapon_is_melee:
		item_id = _active_weapon_item_id
	if not InventoryManager.is_melee_item(item_id):
		return
	var stats: Dictionary = ItemDB.get_item(item_id).get("stats", {})
	var damage: float = maxf(1.0, _first_number(stats.get("damage", 32.0)))
	var attack_speed: float = maxf(0.2, _first_number(stats.get("attack_speed", 2.0)))
	var reach_m: float = BAYONET_ATTACHED_REACH_M if attached else _melee_reach_m(item_id)
	var reach_px: float = reach_m * GameConstants.PIXELS_PER_VISUAL_METER
	damage *= get_melee_panic_damage_multiplier()
	# 应激爆发（狂乱）沿用既有近战倍率；恐慌则进一步拖慢攻击。
	attack_speed *= maxf(0.2, BodyManager.get_melee_multiplier()) * get_melee_panic_cooldown_multiplier()
	var jitter_deg: float = get_melee_panic_jitter_deg(mode)
	var dir: Vector2 = _aim_direction().rotated(deg_to_rad(randf_range(-jitter_deg, jitter_deg)))
	var arc: float = MELEE_THRUST_ARC_RAD if mode == "thrust" else MELEE_SLASH_ARC_RAD
	var ray_count: int = 3 if mode == "thrust" else 7
	_melee_cooldown = maxf(0.15, 1.0 / maxf(0.2, attack_speed))
	var space := get_world_2d().direct_space_state
	var hit_ids: Dictionary = {}
	for i in range(ray_count):
		var t: float = 0.0 if ray_count <= 1 else lerpf(-1.0, 1.0, float(i) / float(ray_count - 1))
		var offset: float = t * arc
		var ray_dir: Vector2 = dir.rotated(offset)
		var from: Vector2 = global_position + ray_dir * 16.0
		var query := PhysicsRayQueryParameters2D.create(from, from + ray_dir * reach_px, 3, [get_rid()])
		var hit: Dictionary = space.intersect_ray(query)
		if hit.is_empty():
			continue
		var collider = hit.get("collider")
		if collider == null:
			continue
		var id: int = collider.get_instance_id()
		if hit_ids.has(id):
			continue
		hit_ids[id] = true
		if collider.has_method("apply_damage"):
			collider.call("apply_damage", damage, "blade")
	_spawn_melee_fx(mode, dir, reach_px)
	_camera_kick = -dir * 1.5
	_gun_noise_pulse = maxf(_gun_noise_pulse, 1.0)

func _melee_reach_m(item_id: String) -> float:
	if InventoryManager.is_bayonet_item(item_id):
		return BAYONET_HELD_REACH_M
	var reach: float = _first_number(ItemDB.get_item(item_id).get("stats", {}).get("reach", 1.0))
	return maxf(0.5, reach)

func get_panic_melee_factor() -> float:
	return clampf(BodyManager.panic / 100.0, 0.0, 1.0)

func get_melee_panic_jitter_deg(mode: String = "") -> float:
	var use_mode: String = mode if mode != "" else get_melee_mode()
	var base: float = MELEE_PANIC_THRUST_JITTER_DEG if use_mode == "thrust" else MELEE_PANIC_SLASH_JITTER_DEG
	return base * get_panic_melee_factor()

func get_melee_reticle_jitter_deg() -> float:
	return get_melee_panic_jitter_deg()

func get_melee_panic_cooldown_multiplier() -> float:
	return 1.0 + MELEE_PANIC_COOLDOWN_PENALTY * get_panic_melee_factor()

func get_melee_panic_damage_multiplier() -> float:
	return 1.0 - MELEE_PANIC_DAMAGE_PENALTY * get_panic_melee_factor()

func _update_guard_state() -> void:
	var guard_now: bool = _aiming and _can_use_weapons() and _is_current_melee_mode()
	if guard_now and not _guard_active:
		_guard_started_msec = Time.get_ticks_msec()
	_guard_active = guard_now

func is_guarding() -> bool:
	return _guard_active

func get_guard_parry_window_seconds() -> float:
	return GUARD_PARRY_WINDOW_SECONDS * (1.0 - GUARD_PANIC_WINDOW_FACTOR * get_panic_melee_factor())

func is_parry_window() -> bool:
	if not _guard_active:
		return false
	var elapsed: float = float(Time.get_ticks_msec() - _guard_started_msec) / 1000.0
	return elapsed <= get_guard_parry_window_seconds()

func get_guard_weapon_item_id() -> String:
	if is_bayonet_mode():
		return InventoryManager.get_attached_bayonet_item_id()
	if _active_weapon_is_melee:
		return _active_weapon_item_id
	return ""

## 近战来袭：按住右键且正面朝向来源时格挡；刚举起的短暂窗口内为弹反。
## 护甲防御在 BodyManager.apply_damage 中另行结算。
func receive_melee_attack(amount: float, damage_type: String, source_position: Vector2) -> Dictionary:
	var result := {"damage": amount, "blocked": false, "parried": false}
	var item_id: String = get_guard_weapon_item_id()
	var base_block: float = InventoryManager.get_weapon_block_fraction(item_id)
	var to_source: Vector2 = source_position - global_position
	var frontal: bool = to_source.length_squared() > 0.01 \
		and absf(angle_difference(to_source.angle(), facing_angle)) <= GUARD_FRONT_HALF_ANGLE_RAD
	if _guard_active and frontal and base_block > 0.0:
		if is_parry_window():
			result["damage"] = 0.0
			result["blocked"] = true
			result["parried"] = true
			EventBus.hud_message.emit("弹反成功！", "success")
			return result
		var panic_frac: float = get_panic_melee_factor()
		var effective_block: float = base_block * (1.0 - GUARD_PANIC_BLOCK_PENALTY * panic_frac)
		result["damage"] = amount * (1.0 - effective_block)
		result["blocked"] = true
		result["block_value"] = effective_block
		EventBus.hud_message.emit("格挡：本次近战伤害降低 %d%%。" % int(round(effective_block * 100.0)), "info")
	BodyManager.apply_damage(float(result["damage"]), damage_type)
	return result

func _is_current_melee_mode() -> bool:
	return (_bayonet_mode and InventoryManager.is_bayonet_attached() \
		and InventoryManager.get_active_weapon_slot() == "weapon_main") \
		or _active_weapon_is_melee

func _toggle_bayonet_mode() -> void:
	if InventoryManager.is_bayonet_attached():
		if InventoryManager.get_active_weapon_slot() != "weapon_main":
			if InventoryManager.set_active_weapon_slot("weapon_main"):
				_refresh_active_weapon()
				_bayonet_mode = true
				EventBus.hud_message.emit("已切换到主武器刺刀模式（左键刺击，F 切回射击）。", "info")
			return
		_bayonet_mode = not _bayonet_mode
		EventBus.hud_message.emit("切换为刺刀模式（左键刺击，F 切回射击）。" if _bayonet_mode else "切换为射击模式（右键瞄准，左键开火）。", "info")
		return
	var secondary_id: String = InventoryManager.get_secondary_weapon_item_id()
	if not InventoryManager.is_bayonet_item(secondary_id):
		return
	var target_slot: String = "weapon_secondary" if InventoryManager.get_active_weapon_slot() == "weapon_main" else "weapon_main"
	if InventoryManager.set_active_weapon_slot(target_slot):
		_refresh_active_weapon()
		EventBus.hud_message.emit("已切换到%s。" % ("手持刺刀" if target_slot == "weapon_secondary" else "射击武器"), "info")

func _toggle_melee_mode() -> void:
	if not _active_weapon_is_melee or _active_melee_modes.size() <= 1:
		return
	var index: int = _active_melee_modes.find(_melee_mode)
	if index < 0:
		index = 0
	_melee_mode = String(_active_melee_modes[(index + 1) % _active_melee_modes.size()])
	EventBus.hud_message.emit("攻击方式切换为：%s。" % ("刺击（窄直线）" if _melee_mode == "thrust" else "劈砍（宽弧线）"), "info")

func _spawn_muzzle_fx(pos: Vector2, dir: Vector2) -> void:
	if get_parent() == null:
		return
	var flash = COMBAT_FX.new()
	flash.kind = "flash"
	flash.duration = 0.09
	flash.radius = 15.0
	flash.color = Color(1.0, 0.82, 0.42, 1.0)
	get_parent().add_child(flash)
	flash.global_position = pos
	var smoke = COMBAT_FX.new()
	smoke.kind = "smoke"
	smoke.duration = 0.42
	smoke.radius = 8.0
	get_parent().add_child(smoke)
	smoke.global_position = pos + dir * 8.0

func _spawn_tracer_fx(pos: Vector2, end_pos: Vector2) -> void:
	if get_parent() == null:
		return
	var tracer = COMBAT_FX.new()
	tracer.kind = "tracer"
	tracer.duration = 0.12
	tracer.end_point = end_pos - pos
	tracer.color = Color(1.0, 0.90, 0.62, 1.0)
	get_parent().add_child(tracer)
	tracer.global_position = pos

func _spawn_impact_fx(pos: Vector2) -> void:
	if get_parent() == null:
		return
	var impact = COMBAT_FX.new()
	impact.kind = "impact"
	impact.duration = 0.22
	impact.radius = 14.0
	get_parent().add_child(impact)
	impact.global_position = pos

func _spawn_melee_fx(mode: String, dir: Vector2, reach_px: float) -> void:
	if get_parent() == null:
		return
	var fx = COMBAT_FX.new()
	if mode == "thrust":
		fx.kind = "thrust"
		fx.duration = 0.14
		fx.radius = reach_px
		fx.color = Color(0.94, 0.97, 1.0, 1.0)
		fx.rotation = dir.angle()
		get_parent().add_child(fx)
		fx.global_position = global_position
	else:
		fx.kind = "slash"
		fx.duration = 0.18
		fx.radius = reach_px
		fx.arc_from = -MELEE_SLASH_ARC_RAD
		fx.arc_to = MELEE_SLASH_ARC_RAD
		fx.color = Color(0.92, 0.95, 1.0, 1.0)
		fx.rotation = dir.angle()
		get_parent().add_child(fx)
		fx.global_position = global_position

# ---- 状态机 ----
func _update_state(input_dir: Vector2) -> void:
	# 冲刺锁定解除：疲劳降到 70 以下
	if sprint_locked and BodyManager.fatigue < FATIGUE_SPRINT_RELOCK:
		sprint_locked = false

	var old_state: int = move_state
	if input_dir == Vector2.ZERO:
		move_state = MoveState.IDLE
	elif Input.is_action_pressed("sprint") and _can_sprint():
		move_state = MoveState.SPRINT
	elif Input.is_action_pressed("crouch"):
		move_state = MoveState.CROUCH
	else:
		move_state = MoveState.WALK

	# 冲刺硬截止：疲劳达到 90，锁定并退回步行（应激爆发期间暂停判定）
	if move_state == MoveState.SPRINT and not BodyManager.is_stress_burst_active() \
			and BodyManager.fatigue >= FATIGUE_SPRINT_CUTOFF:
		sprint_locked = true
		move_state = MoveState.CROUCH if Input.is_action_pressed("crouch") else MoveState.WALK

	# 疲劳 ≥70 时结束冲刺进入冷却，降到 70 以下才能再次冲刺
	if old_state == MoveState.SPRINT and move_state != MoveState.SPRINT \
			and BodyManager.fatigue >= FATIGUE_SLOW_THRESHOLD:
		sprint_locked = true

func _can_sprint() -> bool:
	# L1-2 4.1 冲刺准入：疲劳<90、无腿部重伤、载重≤125%、无强制减速/硬直
	if not BodyManager.is_stress_burst_active():
		if sprint_locked or BodyManager.fatigue >= FATIGUE_SPRINT_CUTOFF:
			return false
	if _has_leg_injury() or _is_overloaded() or _is_in_hardlock():
		return false
	return true

func _sync_body_activity() -> void:
	match move_state:
		MoveState.SPRINT:
			BodyManager.set_activity(BodyManager.Activity.RUN)
		MoveState.CROUCH:
			BodyManager.set_activity(BodyManager.Activity.SNEAK)
		MoveState.WALK:
			BodyManager.set_activity(BodyManager.Activity.WALK)
		_:
			BodyManager.set_activity(BodyManager.Activity.IDLE)

func _sync_body_visual(is_moving: bool) -> void:
	if actor_body == null:
		return
	actor_body.set_visual_direction(facing_angle)
	var animation_name: String = "idle"
	if is_moving:
		match move_state:
			MoveState.SPRINT:
				animation_name = "run"
			MoveState.CROUCH:
				animation_name = "crouch"
			_:
				animation_name = "walk"
	actor_body.set_visual_animation(animation_name)

# ---- 瞄准点：重量/操控决定追赶速度；小点跟鼠标，圆与人物朝向慢慢跟上 ----
func _update_aim_point(delta: float) -> void:
	var mouse_world: Vector2 = get_global_mouse_position()
	if not _aim_point_initialized:
		_aim_point_world = mouse_world
		_aim_point_initialized = true
		return
	var factor: float = 1.0 - exp(-delta / maxf(_aim_lag_tau, 0.01))
	_aim_point_world = _aim_point_world.lerp(mouse_world, factor)

# ---- 人物朝向（独立于移动方向，跟随延迟后的瞄准点）----
func _update_facing(delta: float = 0.0) -> void:
	var target: Vector2 = _aim_point_world - global_position
	if target.length() > 1.0:
		var target_angle: float = target.angle()
		var factor: float = 1.0 - exp(-delta / maxf(_body_turn_tau, 0.01))
		facing_angle = lerp_angle(facing_angle, target_angle, factor)
	facing_indicator.rotation = facing_angle

# ---- 视野光：朝向 + 昼夜参数 ----
func _update_vision(delta: float = 0.0) -> void:
	vision_light.rotation = facing_angle
	var day_factor: float = _daylight_factor(_current_hour_float())
	var night_radius: float = VISION_RADIUS_NIGHT if has_light else VISION_RADIUS_NIGHT_NO_LIGHT
	var base_radius: float = lerp(night_radius, VISION_RADIUS_DAY, day_factor)
	base_radius *= BodyManager.get_vision_multiplier()
	_aim_vision_blend = lerpf(
		_aim_vision_blend,
		1.0 if _aiming else 0.0,
		1.0 - exp(-AIM_VISION_BLEND_SPEED * delta))
	_aim_vision_blend = clampf(_aim_vision_blend, 0.0, 1.0)
	# 白天瞄准看得很远；夜间瞄准不额外延长清晰距离（只收窄视锥）。
	var aim_radius_mult: float = lerpf(1.0, AIM_RADIUS_MULT, day_factor)
	var radius: float = base_radius * lerpf(1.0, aim_radius_mult, _aim_vision_blend)
	# 纹理世界直径 = 2 × 半径
	vision_light.texture_scale = (radius * 2.0) / LIGHT_TEXTURE_SIZE
	# 旧点光源视野已交由后处理 shader，停用加法光（保留节点与纹理生成）
	vision_light.energy = 0.0
	# 白天宽、夜晚窄；瞄准时平滑收窄，同时清晰距离极远。
	var night_half: float = HALF_FOV_DEGREES[NIGHT_BASE_FOV_INDEX] if has_light else HALF_FOV_DEGREES[NIGHT_NO_LIGHT_FOV_INDEX]
	var base_half: float = lerp(night_half, HALF_FOV_DEGREES[DAY_BASE_FOV_INDEX], day_factor)
	_current_half_fov = lerpf(base_half, AIM_HALF_FOV_DEGREES, _aim_vision_blend)
	var nearest_index: int = 0
	var nearest_delta: float = 999.0
	for i in range(FOV_STEPS):
		var delta_angle: float = absf(HALF_FOV_DEGREES[i] - _current_half_fov)
		if delta_angle < nearest_delta:
			nearest_delta = delta_angle
			nearest_index = i
	_current_tex_index = nearest_index
	_current_radius = radius
	vision_light.texture = _vision_textures[nearest_index]
	_update_carried_light()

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
	var has_input: bool = input_dir.length_squared() > 0.0001
	var want_dir: Vector2 = input_dir.normalized() if has_input else Vector2.ZERO
	if move_state != MoveState.SPRINT or not has_input:
		_sprint_reversing = false
	elif move_state == MoveState.SPRINT:
		var actual_speed: float = velocity.length()
		if _sprint_reversing:
			# 反向后若输入又转回当前方向附近，或已经减速到静止，则退出反向减速
			if want_dir.dot(_move_dir) >= SPRINT_REVERSE_DOT or actual_speed <= ACTUALLY_MOVING_SPEED:
				_sprint_reversing = false
		elif actual_speed > ACTUALLY_MOVING_SPEED and want_dir.dot(_move_dir) < SPRINT_REVERSE_DOT:
			# 冲刺中反向：取消转向插值，先保持当前朝向主动减速
			_sprint_reversing = true
			_dir_turning = false

	var target_speed: float = 0.0
	var accel: float = ACCEL_STOP
	if has_input:
		if _sprint_reversing:
			# 冲刺反向：目标速度 0，按主动减速 8.0 先归零
			target_speed = 0.0
			accel = ACCEL_STOP
		else:
			_update_move_direction(input_dir, delta)
			var modifier: float = _body_modifier()
			var base_speed: float = _base_speeds[move_state]
			target_speed = max(base_speed * modifier, base_speed * MIN_SPEED_RATIO)
			if _aiming:
				target_speed *= AIM_SPEED_MULT
			accel = _current_accel(input_dir)

	if _sprint_reversing:
		velocity = velocity.move_toward(Vector2.ZERO, ACCEL_STOP * delta)
	else:
		var current_speed: float = velocity.length()
		var new_speed: float = move_toward(current_speed, target_speed, accel * delta)
		if has_input:
			# 方向由 _move_dir 插值得到；速度大小仍按 L1-2 的加速度单独平滑
			velocity = _move_dir * new_speed
		elif current_speed > 0.0001:
			# 松开移动键：保持当前速度方向减速到 0
			velocity = velocity / current_speed * new_speed
		else:
			velocity = Vector2.ZERO
	move_and_slide()

func _update_move_direction(input_dir: Vector2, delta: float) -> void:
	var new_target: Vector2 = input_dir.normalized()
	# 起步、停顿后重新起步或近乎静止时直接采用输入方向，避免低速弧线移动
	if velocity.length() <= ACTUALLY_MOVING_SPEED:
		_snap_move_direction(new_target)
		return
	if new_target.distance_squared_to(_move_dir_target) > 0.0001:
		_move_dir_target = new_target
		_dir_turn_from = _move_dir
		_dir_turn_to = new_target
		_dir_turn_elapsed = 0.0
		_dir_turning = true
	if _dir_turning:
		_dir_turn_elapsed += delta
		var t: float = clampf(_dir_turn_elapsed / DIRECTION_CHANGE_TIME, 0.0, 1.0)
		# 方向角插值，速度大小不变；180° 反向时按最短角路径插值
		_move_dir = Vector2.from_angle(lerp_angle(_dir_turn_from.angle(), _dir_turn_to.angle(), t))
		if t >= 1.0:
			_move_dir = _dir_turn_to
			_dir_turning = false

func _snap_move_direction(dir: Vector2) -> void:
	_move_dir = dir
	_move_dir_target = dir
	_dir_turn_from = dir
	_dir_turn_to = dir
	_dir_turn_elapsed = 0.0
	_dir_turning = false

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
	# L1-2 3.2 各修正乘法叠加：身体系统 + 负重 + 沼泽地形
	var m: float = BodyManager.get_movement_multiplier()
	var load: float = BodyManager.carry_ratio
	if load >= CARRY_SLOW_2:
		m *= CARRY_MULT_2
	elif load > CARRY_SLOW_1:
		m *= CARRY_MULT_1
	if BodyManager.environmental_swamp:
		m *= SWAMP_MOVE_MULT
	return m

# ---- 预留接口：后续身体/负重/夺控系统接入 ----
func _has_leg_injury() -> bool:
	return BodyManager.has_leg_injury()

func _is_overloaded() -> bool:
	return BodyManager.carry_ratio > CARRY_SPRINT_BLOCK

func _is_in_hardlock() -> bool:
	return (
		BodyManager.is_unconscious()
		or control_override == ControlOverride.STUN
		or control_override == ControlOverride.KNOCKDOWN
		or control_override == ControlOverride.BLEED_PRESS
	)

# ---- 供感知系统读取（IF-E1/E3）----
func _is_actually_moving() -> bool:
	return velocity.length() > ACTUALLY_MOVING_SPEED

func get_noise_radius() -> float:
	# L1-2 6.3：停止移动即停止输出；顶墙/被阻挡时速度归零，也不再产生移动噪音
	var r: float = 0.0
	if _is_actually_moving():
		r = _noise_radius[move_state]
		if BodyManager.is_overloaded():
			r *= NOISE_OVERWEIGHT_MULT
		r *= BodyManager.terrain_noise_multiplier
	# 枪声脉冲来自 W01 的 noise 数据；当前仅用于 HUD 提示与后续 AI 侦听。
	return maxf(r, _gun_noise_pulse)

## IF-E3 潜行低可探测系数：潜行状态 ×0.5，其余状态 ×1.0
func get_stealth_modifier() -> float:
	return STEALTH_DETECTION_MULT if move_state == MoveState.CROUCH else 1.0

## HUD 读取：当前是否处于瞄准状态
func is_aiming() -> bool:
	return _aiming

func has_active_weapon() -> bool:
	return _active_weapon_item_id != "" and (_active_weapon_is_firearm or _active_weapon_is_melee)

## "gun" / "thrust" / "slash" / ""，供 HUD 选择准心样式。
func get_reticle_style() -> String:
	if is_bayonet_mode():
		return "thrust"
	if _active_weapon_is_firearm:
		return "gun"
	if _active_weapon_is_melee:
		return _melee_mode
	return ""

func get_crosshair_spread_deg() -> float:
	return _spread_current_deg

func get_aim_point_world() -> Vector2:
	return _aim_point_world

func get_aim_point_screen() -> Vector2:
	var cam := get_viewport().get_camera_2d()
	if cam != null:
		return cam.get_canvas_transform() * _aim_point_world
	return get_viewport().get_canvas_transform() * _aim_point_world

func get_aim_distance_m() -> float:
	return _aim_point_world.distance_to(global_position) / GameConstants.PIXELS_PER_VISUAL_METER

func get_reticle_radius_px() -> float:
	var spread_deg: float = clampf(_spread_current_deg, 0.1, 60.0)
	var zoom: float = camera.zoom.x if camera != null else 1.0
	var dist_px: float = _aim_point_world.distance_to(global_position)
	return maxf(0.0, tan(deg_to_rad(spread_deg)) * dist_px * zoom)

func get_aim_lag_tau() -> float:
	return _aim_lag_tau

func get_body_turn_tau() -> float:
	return _body_turn_tau

func get_aim_vision_blend() -> float:
	return _aim_vision_blend

func get_aim_camera_offset() -> Vector2:
	return _aim_camera_offset

func is_bayonet_mode() -> bool:
	return _bayonet_mode and InventoryManager.is_bayonet_attached() \
		and InventoryManager.get_active_weapon_slot() == "weapon_main"

func get_melee_mode() -> String:
	if is_bayonet_mode():
		return "thrust"
	return _melee_mode if _active_weapon_is_melee else ""

func get_active_melee_modes() -> Array:
	if is_bayonet_mode():
		return ["thrust"]
	return _active_melee_modes.duplicate()

func is_reloading() -> bool:
	return _reload_active

func is_reload_interrupted() -> bool:
	return _reload_interrupted

func get_reload_progress() -> float:
	if not (_reload_active or _reload_interrupted):
		return 0.0
	return clampf(_reload_progress, 0.0, 1.0)

func get_reload_effective_total_seconds() -> float:
	if not (_reload_active or _reload_interrupted):
		return 0.0
	return _compute_reload_total_seconds()

func get_reload_seconds_remaining() -> float:
	if not (_reload_active or _reload_interrupted):
		return 0.0
	return maxf(0.0, (1.0 - _reload_progress) * _compute_reload_total_seconds())

func get_reload_status_text() -> String:
	if _reload_interrupted:
		return "R 继续"
	var parts: Array[String] = []
	if _reload_failure_penalty > 0.0:
		parts.append("失手 +%.1fs" % _reload_failure_penalty)
	if BodyManager.is_stress_burst_active():
		parts.append("应激发作")
	if BodyManager.fatigue >= 50.0:
		parts.append("疲劳")
	if BodyManager.stress_load >= 30.0:
		parts.append("应激")
	if BodyManager.panic >= 40.0:
		parts.append("恐慌")
	return " · ".join(PackedStringArray(parts))

func get_active_weapon_display_name() -> String:
	if _active_weapon_item_id == "":
		return ""
	return ItemDB.get_item_name(_active_weapon_item_id)

func get_facing_angle() -> float:
	return facing_angle

func get_actor_body() -> Node2D:
	return actor_body

# ---- 供视野后处理读取 ----
func get_current_half_fov() -> float:
	return _current_half_fov

func get_current_clear_radius() -> float:
	return _current_radius
