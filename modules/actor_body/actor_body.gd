extends Node2D

## 玩家与 NPC 通用的身体实体模型（占位美术 + 命中区 + 部位数据）。
## 依据 L1-1：脚底锚点在本节点原点，总高约 1.7 瓦片（82px），Y 轴深度排序由宿主负责。
## 部位：头、躯干、左/右臂、左/右腿，共 6 个命中区。
## 命中区位于独立物理层 HITBOX_COLLISION_LAYER，后续武器/弹道用 collide_with_areas 查询即可。

signal part_hit(part_id: String, damage: float, info: Dictionary)

const HITBOX_COLLISION_LAYER := 4  # 物理层 3；命中区专用，与角色的移动碰撞层分离
const BODY_HEIGHT := 82.0
const PART_IDS: Array[String] = ["head", "torso", "arm_l", "arm_r", "leg_l", "leg_r"]
# 查询重叠时的优先级：头 > 躯干 > 手臂 > 腿；同一位置只返回一个主部位
const PART_PRIORITY: Array[String] = ["head", "torso", "arm_l", "arm_r", "leg_l", "leg_r"]
const PART_LABELS: Dictionary = {
	"head": "头部",
	"torso": "躯干",
	"arm_l": "左臂",
	"arm_r": "右臂",
	"leg_l": "左腿",
	"leg_r": "右腿",
}
const DIRECTION_COUNT := 8
const ANIMATION_FRAMES: Dictionary = {
	"idle": 6,
	"walk": 12,
	"run": 12,
	"crouch": 8,
}
const ANIMATION_FPS: Dictionary = {
	"idle": 3.0,
	"walk": 12.0,
	"run": 18.0,
	"crouch": 8.0,
}

const COLOR_SHADOW := Color(0.0, 0.0, 0.0, 0.28)
const COLOR_COAT := Color(0.30, 0.31, 0.28, 1.0)
const COLOR_COAT_DARK := Color(0.23, 0.23, 0.21, 1.0)
const COLOR_TROUSER := Color(0.24, 0.25, 0.24, 1.0)
const COLOR_BOOT := Color(0.16, 0.14, 0.13, 1.0)
const COLOR_SKIN := Color(0.71, 0.61, 0.51, 1.0)
const COLOR_HAIR := Color(0.17, 0.15, 0.14, 1.0)
const COLOR_SHIRT := Color(0.52, 0.49, 0.42, 1.0)
const COLOR_BELT := Color(0.13, 0.11, 0.10, 1.0)

@export var body_tint: Color = Color.WHITE:
	set(value):
		body_tint = value
		_apply_tint()
@export var hit_areas_enabled: bool = true
# 2D 手绘序列帧图集：每个动画一张图，8 方向 × 该动画帧数。设置后隐藏占位多边形。
@export var idle_sheet: Texture2D
@export var walk_sheet: Texture2D
@export var run_sheet: Texture2D
@export var crouch_sheet: Texture2D
@export var sprite_frame_size: Vector2i = Vector2i(192, 288)
@export var sprite_feet_pixel_y: float = 259.0
@export var sprite_pixel_scale: float = 0.35042735
@export var sprite_texture_filter: CanvasItem.TextureFilter = CanvasItem.TEXTURE_FILTER_NEAREST
# 转向时在旧朝向/新朝向之间做交叉淡化，避免八方向硬切；0 表示关闭
@export_range(0.0, 0.5, 0.01, "suffix:s") var direction_blend_time: float = 0.16
# 目标朝向与当前朝向相差多档时，逐档转动的时间间隔
@export_range(0.0, 0.2, 0.005, "suffix:s") var direction_step_time: float = 0.04

var _parts: Dictionary = {}
var _visuals: Node2D
var _visuals_by_id: Dictionary = {}
var _built: bool = false
var _unshaded_material: CanvasItemMaterial
var _shadow: Polygon2D
var _character_sprite: Sprite2D
var _visual_direction_row: int = 2  # 0=右,1=右下,2=下,3=左下,4=左,5=左上,6=上,7=右上
var _visual_target_row: int = 2
var _visual_animation: String = "idle"
var _visual_speed_scale: float = 1.0
var _anim_clock: float = 0.0
var _has_visual_direction: bool = false
var _turn_step_elapsed: float = 0.0
var _turn_ghosts: Array[Dictionary] = []
var _turn_ghost_serial: int = 0
const MAX_TURN_GHOSTS := 6
const DIRECTION_HYSTERESIS := deg_to_rad(3.0)

func _ready() -> void:
	visibility_layer = 4
	_build()

func _build() -> void:
	if _built:
		return
	_built = true
	_unshaded_material = CanvasItemMaterial.new()
	_unshaded_material.light_mode = CanvasItemMaterial.LIGHT_MODE_UNSHADED
	_build_shadow()
	_visuals = Node2D.new()
	_visuals.name = "Visuals"
	_visuals.visibility_layer = 4
	add_child(_visuals)
	_build_visuals()
	_build_character_sprite()
	if _character_sprite != null:
		_visuals.visible = false
	if hit_areas_enabled:
		_build_hit_areas()
	_apply_tint()

func _apply_tint() -> void:
	if _visuals != null and is_instance_valid(_visuals):
		_visuals.modulate = body_tint
	if _character_sprite != null and is_instance_valid(_character_sprite):
		_character_sprite.modulate = body_tint
	_refresh_ghost_tints()

func _build_shadow() -> void:
	_shadow = Polygon2D.new()
	_shadow.name = "GroundShadow"
	_shadow.polygon = _ellipse_points(Vector2(0.0, 1.0), 23.0, 7.0, 24)
	_shadow.color = COLOR_SHADOW
	_shadow.visibility_layer = 4
	_shadow.material = _unshaded_material
	add_child(_shadow)

func _process(delta: float) -> void:
	if _character_sprite == null:
		return
	_update_turn_ghosts(delta)
	_update_direction_steps(delta)
	var frame_count: int = int(ANIMATION_FRAMES.get(_visual_animation, 1))
	if frame_count <= 1:
		return
	var fps: float = float(ANIMATION_FPS.get(_visual_animation, 8.0))
	_anim_clock += delta * fps * _visual_speed_scale
	_update_sprite_region()

## 设置像素角色朝向（弧度，与玩家 facing_angle 同口径：0=右，+PI/2=下）。
func set_visual_direction(angle: float) -> void:
	if _character_sprite == null:
		return
	var snapped: int = int(round(angle / (PI * 0.25)))
	snapped = ((snapped % DIRECTION_COUNT) + DIRECTION_COUNT) % DIRECTION_COUNT
	# 朝向上/下移动时阈值附近会来回抖动，留 3° 迟滞；切换仍以 45° 为一档
	if _has_visual_direction and snapped != _visual_target_row:
		var step: float = PI * 0.25
		var delta_a: float = absf(wrapf(angle - _visual_target_row * step, -PI, PI))
		if delta_a < step * 0.5 + DIRECTION_HYSTERESIS:
			snapped = _visual_target_row
	if not _has_visual_direction:
		_visual_direction_row = snapped
		_visual_target_row = snapped
		_has_visual_direction = true
		_update_sprite_region()
		return
	if snapped == _visual_target_row:
		return
	var was_idle: bool = _visual_direction_row == _visual_target_row
	_visual_target_row = snapped
	if direction_blend_time <= 0.0:
		# 关闭过渡时保持旧行为：立即切到目标朝向
		_visual_direction_row = snapped
		_turn_step_elapsed = 0.0
		_update_sprite_region()
		return
	if was_idle:
		# 从静止朝向开始转动时，本帧就走出第一档，减少输入延迟
		_turn_step_elapsed = direction_step_time

func _update_direction_steps(delta: float) -> void:
	if _visual_direction_row == _visual_target_row:
		_turn_step_elapsed = 0.0
		return
	_turn_step_elapsed += delta
	if _turn_step_elapsed < direction_step_time:
		return
	_turn_step_elapsed = 0.0
	# 计算最短旋转方向，逐档播放 45° 的朝向动画
	var diff: float = wrapf(float(_visual_target_row - _visual_direction_row), -4.0, 4.0)
	if is_zero_approx(diff):
		return
	# 正好 180° 时固定按正向（右→右下→下…）转动
	var step_dir: int = 1 if diff > 0.0 or is_equal_approx(diff, -4.0) else -1
	if direction_blend_time > 0.0:
		_push_turn_ghost()
	_visual_direction_row = posmod(_visual_direction_row + step_dir, DIRECTION_COUNT)
	_update_sprite_region()

func _push_turn_ghost() -> void:
	if _character_sprite == null or _character_sprite.texture == null:
		return
	while _turn_ghosts.size() >= MAX_TURN_GHOSTS:
		# 丢弃已经最接近淡完的旧残影，腾出槽位
		var oldest_idx: int = 0
		for i in range(1, _turn_ghosts.size()):
			if float(_turn_ghosts[i]["age"]) > float(_turn_ghosts[oldest_idx]["age"]):
				oldest_idx = i
		var drop_sprite: Sprite2D = _turn_ghosts[oldest_idx]["sprite"]
		if is_instance_valid(drop_sprite):
			drop_sprite.queue_free()
		_turn_ghosts.remove_at(oldest_idx)
	_turn_ghost_serial += 1
	var ghost := Sprite2D.new()
	ghost.name = "TurnGhost%d" % _turn_ghost_serial
	ghost.centered = _character_sprite.centered
	ghost.region_enabled = _character_sprite.region_enabled
	ghost.region_rect = _character_sprite.region_rect
	ghost.texture = _character_sprite.texture
	ghost.scale = _character_sprite.scale
	ghost.position = _character_sprite.position
	ghost.flip_h = _character_sprite.flip_h
	ghost.flip_v = _character_sprite.flip_v
	ghost.texture_filter = _character_sprite.texture_filter
	ghost.material = _character_sprite.material
	ghost.visibility_layer = _character_sprite.visibility_layer
	ghost.z_index = _character_sprite.z_index
	ghost.modulate = body_tint
	add_child(ghost)
	# 新残影放在主立绘正上方、旧残影之下：旧层保留上一帧的混合关系
	var main_index: int = _character_sprite.get_index()
	move_child(ghost, main_index + 1)
	_turn_ghosts.append({"sprite": ghost, "age": 0.0})

func _update_turn_ghosts(delta: float) -> void:
	if _turn_ghosts.is_empty():
		return
	for i in range(_turn_ghosts.size() - 1, -1, -1):
		var item: Dictionary = _turn_ghosts[i]
		var sprite: Sprite2D = item["sprite"]
		if not is_instance_valid(sprite):
			_turn_ghosts.remove_at(i)
			continue
		var age: float = float(item["age"]) + delta
		item["age"] = age
		var t: float = clampf(age / maxf(direction_blend_time, 0.001), 0.0, 1.0)
		if t >= 1.0:
			sprite.queue_free()
			_turn_ghosts.remove_at(i)
		else:
			# 线性淡出：t=0 时旧朝向完全盖住新朝向，最后平滑露出新朝向
			sprite.modulate = Color(body_tint.r, body_tint.g, body_tint.b, body_tint.a * (1.0 - t))

func _refresh_ghost_tints() -> void:
	for item in _turn_ghosts:
		var sprite: Sprite2D = item["sprite"]
		if not is_instance_valid(sprite):
			continue
		var t: float = clampf(float(item["age"]) / maxf(direction_blend_time, 0.001), 0.0, 1.0)
		sprite.modulate = Color(body_tint.r, body_tint.g, body_tint.b, body_tint.a * (1.0 - t))

## 切换动画：idle / walk / run / crouch；speed_scale 可进一步调步速。
func set_visual_animation(animation_name: String, speed_scale: float = 1.0) -> void:
	if _character_sprite == null:
		return
	var wanted: String = animation_name if ANIMATION_FRAMES.has(animation_name) else "idle"
	if _sheet_for_animation(wanted) == null:
		wanted = "idle"
		if _sheet_for_animation(wanted) == null:
			return
	var changed: bool = wanted != _visual_animation or not is_equal_approx(_visual_speed_scale, speed_scale)
	_visual_animation = wanted
	_visual_speed_scale = max(0.1, speed_scale)
	if changed:
		_anim_clock = 0.0
		_update_sprite_region()

## 兼容旧接口：true 播放行走，false 播放待机。
func set_visual_moving(moving: bool, speed_scale: float = 1.0) -> void:
	set_visual_animation("walk" if moving else "idle", speed_scale)

func _sheet_for_animation(animation_name: String) -> Texture2D:
	match animation_name:
		"idle":
			if idle_sheet != null:
				return idle_sheet
		"walk":
			if walk_sheet != null:
				return walk_sheet
		"run":
			if run_sheet != null:
				return run_sheet
		"crouch":
			if crouch_sheet != null:
				return crouch_sheet
	# 任一动作为空时退回行走图集（没有则退回任意可用图集）
	for fallback in [walk_sheet, idle_sheet, run_sheet, crouch_sheet]:
		if fallback != null:
			return fallback
	return null

func _update_sprite_region() -> void:
	if _character_sprite == null:
		return
	var sheet: Texture2D = _sheet_for_animation(_visual_animation)
	if sheet == null:
		return
	if _character_sprite.texture != sheet:
		_character_sprite.texture = sheet
	var frame_count: int = max(1, int(ANIMATION_FRAMES.get(_visual_animation, 1)))
	# 实际列数按表宽自适应：单帧表（每方向仅 1 列）column 自动归零，多帧表正常播放
	var columns: int = max(1, int(sheet.get_width() / sprite_frame_size.x))
	var column: int = (int(floor(_anim_clock)) % frame_count) % columns
	_character_sprite.region_rect = Rect2(
		float(column * sprite_frame_size.x),
		float(_visual_direction_row * sprite_frame_size.y),
		float(sprite_frame_size.x),
		float(sprite_frame_size.y)
	)

func _build_character_sprite() -> void:
	if idle_sheet == null and walk_sheet == null and run_sheet == null and crouch_sheet == null:
		return
	_character_sprite = Sprite2D.new()
	_character_sprite.name = "CharacterSprite"
	_character_sprite.region_enabled = true
	_character_sprite.centered = true
	# 帧内脚底像素对齐本节点原点（脚底锚点）
	_character_sprite.scale = Vector2(sprite_pixel_scale, sprite_pixel_scale)
	_character_sprite.position = Vector2(
		0.0,
		(float(sprite_frame_size.y) * 0.5 - sprite_feet_pixel_y) * sprite_pixel_scale
	)
	# 默认最近邻（像素资产）；手绘高清图可在场景里改为 LINEAR
	_character_sprite.texture_filter = sprite_texture_filter
	_character_sprite.material = _unshaded_material
	_character_sprite.visibility_layer = 4
	add_child(_character_sprite)
	_update_sprite_region()

# =====================================================================
# 可见占位身体
# =====================================================================

func _build_visuals() -> void:
	var leg_l: Node2D = _new_visual("leg_l")
	_add_poly(leg_l, _pts([Vector2(-13.0, -29.0), Vector2(-4.0, -29.0), Vector2(-3.0, -6.0), Vector2(-12.0, -6.0)]), COLOR_TROUSER)
	_add_poly(leg_l, _pts([Vector2(-13.0, -6.0), Vector2(-3.0, -6.0), Vector2(-2.0, 0.0), Vector2(-12.0, 0.0)]), COLOR_BOOT)

	var leg_r: Node2D = _new_visual("leg_r")
	_add_poly(leg_r, _pts([Vector2(4.0, -29.0), Vector2(13.0, -29.0), Vector2(12.0, -6.0), Vector2(3.0, -6.0)]), COLOR_TROUSER)
	_add_poly(leg_r, _pts([Vector2(3.0, -6.0), Vector2(13.0, -6.0), Vector2(12.0, 0.0), Vector2(2.0, 0.0)]), COLOR_BOOT)

	var torso: Node2D = _new_visual("torso")
	# 脖子
	_add_poly(torso, _pts([Vector2(-4.0, -69.0), Vector2(4.0, -69.0), Vector2(4.0, -61.0), Vector2(-4.0, -61.0)]), COLOR_SKIN)
	# 外套
	_add_poly(torso, _pts([Vector2(-16.0, -65.0), Vector2(16.0, -65.0), Vector2(14.0, -35.0), Vector2(13.0, -29.0), Vector2(-13.0, -29.0), Vector2(-14.0, -35.0)]), COLOR_COAT)
	# 内衬
	_add_poly(torso, _pts([Vector2(-5.0, -65.0), Vector2(5.0, -65.0), Vector2(0.0, -54.0)]), COLOR_SHIRT)
	# 腰带
	_add_poly(torso, _pts([Vector2(-14.0, -39.0), Vector2(14.0, -39.0), Vector2(13.0, -32.0), Vector2(-13.0, -32.0)]), COLOR_BELT)

	var arm_l: Node2D = _new_visual("arm_l")
	_add_poly(arm_l, _pts([Vector2(-23.0, -64.0), Vector2(-17.0, -66.0), Vector2(-14.0, -40.0), Vector2(-20.0, -34.0)]), COLOR_COAT_DARK)
	_add_poly(arm_l, _pts([Vector2(-20.0, -34.0), Vector2(-15.0, -37.0), Vector2(-15.0, -30.0), Vector2(-20.0, -31.0)]), COLOR_SKIN)

	var arm_r: Node2D = _new_visual("arm_r")
	_add_poly(arm_r, _pts([Vector2(23.0, -64.0), Vector2(17.0, -66.0), Vector2(14.0, -40.0), Vector2(20.0, -34.0)]), COLOR_COAT_DARK)
	_add_poly(arm_r, _pts([Vector2(20.0, -34.0), Vector2(15.0, -37.0), Vector2(15.0, -30.0), Vector2(20.0, -31.0)]), COLOR_SKIN)

	var head: Node2D = _new_visual("head")
	_add_poly(head, _ellipse_points(Vector2(0.0, -73.0), 8.0, 8.0, 20), COLOR_SKIN)
	_add_poly(head, _pts([Vector2(-9.0, -75.0), Vector2(-8.0, -79.0), Vector2(-4.0, -82.0), Vector2(2.0, -82.0), Vector2(8.0, -79.0), Vector2(9.0, -75.0), Vector2(6.0, -77.0), Vector2(0.0, -78.0), Vector2(-6.0, -77.0)]), COLOR_HAIR)

func _new_visual(id: String) -> Node2D:
	var node := Node2D.new()
	node.name = id
	node.visibility_layer = 4
	_visuals.add_child(node)
	_visuals_by_id[id] = node
	return node

func _add_poly(parent: Node2D, points: PackedVector2Array, color: Color) -> Polygon2D:
	var poly := Polygon2D.new()
	poly.polygon = points
	poly.color = color
	poly.visibility_layer = 4
	poly.material = _unshaded_material
	parent.add_child(poly)
	return poly

func _pts(points: Array) -> PackedVector2Array:
	var arr := PackedVector2Array()
	for point in points:
		arr.append(point)
	return arr

func _ellipse_points(center: Vector2, rx: float, ry: float, segments: int = 20) -> PackedVector2Array:
	var arr := PackedVector2Array()
	for i in range(segments):
		var a := TAU * float(i) / float(segments)
		arr.append(center + Vector2(cos(a) * rx, sin(a) * ry))
	return arr

# =====================================================================
# 命中区
# =====================================================================

func _build_hit_areas() -> void:
	# 与新的 3D 写实人体比例对齐（局部单位：1 像素，人体高 82）
	_add_hit_area("head", _make_circle_shape(10.0), Vector2(0.0, -72.0))
	_add_hit_area("torso", _make_rect_shape(Vector2(16.0, 26.0)), Vector2(0.0, -45.0))
	_add_hit_area("arm_l", _make_rect_shape(Vector2(6.0, 23.0)), Vector2(-9.0, -46.0))
	_add_hit_area("arm_r", _make_rect_shape(Vector2(6.0, 23.0)), Vector2(9.0, -46.0))
	_add_hit_area("leg_l", _make_rect_shape(Vector2(7.0, 37.0)), Vector2(-4.0, -18.5))
	_add_hit_area("leg_r", _make_rect_shape(Vector2(7.0, 37.0)), Vector2(4.0, -18.5))

func _make_circle_shape(radius: float) -> CircleShape2D:
	var shape := CircleShape2D.new()
	shape.radius = radius
	return shape

func _make_rect_shape(size: Vector2) -> RectangleShape2D:
	var shape := RectangleShape2D.new()
	shape.size = size
	return shape

func _add_hit_area(part_id: String, shape: Shape2D, offset: Vector2) -> void:
	var area := Area2D.new()
	area.name = "Hit_" + part_id
	area.collision_layer = HITBOX_COLLISION_LAYER
	area.collision_mask = 0
	area.monitoring = false
	area.monitorable = true
	area.set_meta("part_id", part_id)
	area.set_meta("actor_body", self)
	area.add_to_group("actor_body_hitbox")
	add_child(area)
	var shape_node := CollisionShape2D.new()
	shape_node.name = "Shape"
	shape_node.shape = shape
	shape_node.position = offset
	area.add_child(shape_node)
	_parts[part_id] = {
		"id": part_id,
		"label": String(PART_LABELS.get(part_id, part_id)),
		"area": area,
		"shape_node": shape_node,
		"visual": _visuals_by_id.get(part_id, null),
		"priority": PART_PRIORITY.find(part_id),
	}

# =====================================================================
# 查询接口（供后续战斗/感知/UI 使用）
# =====================================================================

## 世界坐标查询命中部位；返回 "" 表示未命中身体。
func get_part_at(world_pos: Vector2) -> String:
	if _parts.is_empty():
		return ""
	var local_pos: Vector2 = to_local(world_pos)
	for part_id in PART_PRIORITY:
		if not _parts.has(part_id):
			continue
		if _part_contains(part_id, local_pos):
			return part_id
	return ""

func _part_contains(part_id: String, local_pos: Vector2) -> bool:
	var entry: Dictionary = _parts[part_id]
	var shape_node: CollisionShape2D = entry["shape_node"]
	var shape: Shape2D = shape_node.shape
	if shape == null:
		return false
	var point: Vector2 = shape_node.transform.affine_inverse() * local_pos
	if shape is CircleShape2D:
		var circle: CircleShape2D = shape
		return point.length() <= circle.radius
	if shape is RectangleShape2D:
		var rect: RectangleShape2D = shape
		return abs(point.x) <= rect.size.x * 0.5 and abs(point.y) <= rect.size.y * 0.5
	return false

func get_part_area(part_id: String) -> Area2D:
	if not _parts.has(part_id):
		return null
	return _parts[part_id]["area"]

func get_hit_areas() -> Array[Area2D]:
	var result: Array[Area2D] = []
	for part_id in PART_IDS:
		var area: Area2D = get_part_area(part_id)
		if area != null:
			result.append(area)
	return result

func get_part_ids() -> Array[String]:
	return PART_IDS.duplicate()

func get_part_label(part_id: String) -> String:
	if _parts.has(part_id):
		return String(_parts[part_id]["label"])
	return ""

## 从命中 Area2D 反查部位；必须是本 ActorBody 的命中区。
func get_part_by_area(area: Node) -> String:
	if area == null or not area.has_meta("part_id"):
		return ""
	if area.get_meta("actor_body") != self:
		return ""
	return String(area.get_meta("part_id"))

## 世界坐标下某部位的命中形状中心
func get_part_center_global(part_id: String) -> Vector2:
	if not _parts.has(part_id):
		return global_position
	var shape_node: CollisionShape2D = _parts[part_id]["shape_node"]
	return shape_node.global_position

## 外部战斗系统命中部位后调用；本模型只发出信号，生命/伤势结算由宿主决定。
func register_hit(part_id: String, damage: float, info: Dictionary = {}) -> void:
	if not _parts.has(part_id):
		return
	part_hit.emit(part_id, damage, info)

func get_body_height() -> float:
	return BODY_HEIGHT
