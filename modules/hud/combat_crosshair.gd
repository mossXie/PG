extends Control

## 战斗准心（最上层、暂停时也处理）：
## - 只有按住右键瞄准时才显示；不瞄准时恢复自定义鼠标指针。
## - 中心 2×2 小点始终贴鼠标（实时、无插值）。
## - 枪械：在“延迟后的实际瞄准点”画一个圆，圆半径 = 当前最大散布在瞄准距离上的像素半径。
##   子弹以圆心为弹道中心，因此子弹最大散布不会超出这个圆。
## - 刺刀/近战：按攻击方式显示窄直线（刺）或宽弧线（劈砍）。
## - 面板/暂停打开时隐藏准心并恢复鼠标。

const DOT_SIZE := 2.0
const DOT_COLOR := Color(0.98, 0.88, 0.55, 1.0)
const GUN_COLOR := Color(0.96, 0.91, 0.78, 0.98)
const THRUST_COLOR := Color(0.86, 0.94, 1.0, 0.98)
const SLASH_COLOR := Color(0.98, 0.86, 0.58, 0.98)
const OUTLINE := Color(0.035, 0.03, 0.025, 0.92)
const MIN_GUN_RADIUS := 4.0
const THRUST_HALF_LENGTH := 15.0
const THRUST_TIP_LENGTH := 19.0
const SLASH_ARC_RADIUS := 18.0
const SLASH_ARC_HALF_ANGLE_DEG := 62.0

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_process(true)

func _process(_delta: float) -> void:
	var player := get_tree().get_first_node_in_group("player")
	var should_show: bool = false
	if player != null and not get_tree().paused:
		if player.has_method("is_aiming") and bool(player.call("is_aiming")) \
				and player.has_method("has_active_weapon") and bool(player.call("has_active_weapon")):
			should_show = true
	visible = should_show
	# 瞄准时隐藏系统鼠标，用准心替代；松开右键恢复 CursorManager 设置的自定义 UI 指针。
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN if should_show else Input.MOUSE_MODE_VISIBLE
	if should_show:
		queue_redraw()

func _draw() -> void:
	if not visible:
		return
	var player := get_tree().get_first_node_in_group("player")
	if player == null:
		return
	var style: String = String(player.call("get_reticle_style"))
	var mouse_pos: Vector2 = get_viewport().get_mouse_position()
	var aim_screen: Vector2 = player.call("get_aim_point_screen")
	var player_screen: Vector2 = (player as Node2D).get_global_transform_with_canvas().origin
	var aim_dir: Vector2 = aim_screen - player_screen
	if aim_dir.length() <= 1.0:
		aim_dir = Vector2.from_angle(float(player.call("get_facing_angle")))
	aim_dir = aim_dir.normalized()
	if style == "thrust" or style == "slash":
		# 恐慌让近战准心轻微抖动，提示攻击方向会偏离；实际偏差按恐慌随机产生。
		var jitter_deg: float = float(player.call("get_melee_reticle_jitter_deg"))
		if jitter_deg > 0.01:
			var t: float = float(Time.get_ticks_msec()) / 1000.0
			var wobble: float = sin(t * 17.0) * 0.65 + sin(t * 29.3 + 1.7) * 0.35
			aim_dir = aim_dir.rotated(deg_to_rad(jitter_deg * wobble))
	match style:
		"gun":
			_draw_gun(aim_screen, float(player.call("get_reticle_radius_px")))
		"thrust":
			_draw_thrust(aim_screen, aim_dir)
		"slash":
			_draw_slash(aim_screen, aim_dir)
	# 2×2 小点：鼠标实时位置，无延迟；1px 深色描边便于叠在靶面/亮地上辨认。
	draw_rect(Rect2(mouse_pos - Vector2(DOT_SIZE + 2.0, DOT_SIZE + 2.0) * 0.5, Vector2(DOT_SIZE + 2.0, DOT_SIZE + 2.0)), OUTLINE)
	draw_rect(Rect2(mouse_pos - Vector2(DOT_SIZE, DOT_SIZE) * 0.5, Vector2(DOT_SIZE, DOT_SIZE)), DOT_COLOR)

func _draw_gun(aim_pos: Vector2, radius: float) -> void:
	var r: float = maxf(MIN_GUN_RADIUS, radius)
	draw_arc(aim_pos, r, 0.0, TAU, 64, OUTLINE, 4.0, true)
	draw_arc(aim_pos, r, 0.0, TAU, 64, GUN_COLOR, 1.5, true)

func _draw_thrust(aim_pos: Vector2, dir: Vector2) -> void:
	var tail: Vector2 = aim_pos - dir * THRUST_HALF_LENGTH
	var tip: Vector2 = aim_pos + dir * THRUST_TIP_LENGTH
	draw_line(tail, tip, OUTLINE, 4.0, true)
	draw_line(tail, tip, THRUST_COLOR, 1.6, true)
	# 尖端两枚短斜线，强调“直刺”方向。
	var side: Vector2 = dir.orthogonal() * 5.0
	draw_line(tip, tip - dir * 7.0 + side, OUTLINE, 4.0, true)
	draw_line(tip, tip - dir * 7.0 - side, OUTLINE, 4.0, true)
	draw_line(tip, tip - dir * 7.0 + side, THRUST_COLOR, 1.4, true)
	draw_line(tip, tip - dir * 7.0 - side, THRUST_COLOR, 1.4, true)

func _draw_slash(aim_pos: Vector2, dir: Vector2) -> void:
	var center_angle: float = dir.angle()
	var half_angle: float = deg_to_rad(SLASH_ARC_HALF_ANGLE_DEG)
	draw_arc(aim_pos, SLASH_ARC_RADIUS, center_angle - half_angle, center_angle + half_angle, 24, OUTLINE, 4.0, true)
	draw_arc(aim_pos, SLASH_ARC_RADIUS, center_angle - half_angle, center_angle + half_angle, 24, SLASH_COLOR, 1.6, true)
	# 弧线两端各加一条短径向线，形成宽弧/劈砍的指向。
	for sign_value in [-1.0, 1.0]:
		var edge_angle: float = center_angle + sign_value * half_angle
		var edge: Vector2 = aim_pos + Vector2.from_angle(edge_angle) * SLASH_ARC_RADIUS
		var inward: Vector2 = Vector2.from_angle(edge_angle) * 5.0
		draw_line(edge - inward, edge + inward, OUTLINE, 4.0, true)
		draw_line(edge - inward, edge + inward, SLASH_COLOR, 1.4, true)
