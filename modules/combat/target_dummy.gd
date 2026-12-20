extends StaticBody2D

## 可受击的练习靶：用于验证枪械/刺刀命中与伤害。
## 碰撞层 2，玩家不会撞到它；子弹/近战射线 mask 3 可命中。
## enemy_marker=true 时同时属于 enemy 组，绘制为红色敌军标记靶（用于验证恐慌/距离判定）。

const MAX_HP := 100.0
const RESPAWN_SECONDS := 4.0
const TARGET_RADIUS := 22.0

var hp: float = MAX_HP
var _flash: float = 0.0
var _respawn: float = 0.0
var _dead: bool = false
var enemy_marker: bool = false

func _ready() -> void:
	collision_layer = 2
	collision_mask = 0
	add_to_group("target_dummy")
	add_to_group("damageable")
	if enemy_marker:
		add_to_group("enemy")
	var shape := CollisionShape2D.new()
	var circle := CircleShape2D.new()
	circle.radius = TARGET_RADIUS
	shape.shape = circle
	add_child(shape)
	z_index = 5
	queue_redraw()

func _physics_process(delta: float) -> void:
	if _flash > 0.0:
		_flash = maxf(0.0, _flash - delta)
		queue_redraw()
	if _dead:
		_respawn -= delta
		if _respawn <= 0.0:
			_respawn_target()
		queue_redraw()

func apply_damage(amount: float, _damage_type: String = "bullet") -> void:
	if _dead or amount <= 0.0:
		return
	hp = maxf(0.0, hp - amount)
	_flash = 0.15
	queue_redraw()
	if hp <= 0.0:
		_dead = true
		_respawn = RESPAWN_SECONDS
		visible = false
		collision_layer = 0
		queue_redraw()
		if enemy_marker:
			EventBus.hud_message.emit("敌军标记靶被击倒，%.0f 秒后重置。" % RESPAWN_SECONDS, "success")
		else:
			EventBus.hud_message.emit("靶子被击倒，%.0f 秒后重置。" % RESPAWN_SECONDS, "success")

func _respawn_target() -> void:
	hp = MAX_HP
	_dead = false
	visible = true
	collision_layer = 2
	queue_redraw()

func _draw() -> void:
	# 木桩和靶面
	draw_rect(Rect2(-5.0, 18.0, 10.0, 34.0), Color(0.27, 0.20, 0.13, 1.0))
	draw_rect(Rect2(-18.0, 50.0, 36.0, 4.0), Color(0.18, 0.13, 0.09, 1.0))
	draw_circle(Vector2.ZERO, 23.0, Color(0.50, 0.38, 0.22, 1.0))
	if enemy_marker:
		draw_circle(Vector2.ZERO, 20.0, Color(0.40, 0.13, 0.12, 1.0))
		draw_circle(Vector2.ZERO, 14.0, Color(0.68, 0.22, 0.18, 1.0))
		draw_circle(Vector2.ZERO, 8.0, Color(0.28, 0.08, 0.08, 1.0))
		draw_circle(Vector2.ZERO, 3.0, Color(0.92, 0.72, 0.58, 1.0))
		# 红色标记旗与感叹号，提醒这是“敌军”而非普通练习靶。
		draw_rect(Rect2(-2.0, -66.0, 3.0, 36.0), Color(0.18, 0.12, 0.08, 1.0))
		draw_colored_polygon(PackedVector2Array([Vector2(1.0, -66.0), Vector2(26.0, -58.0), Vector2(1.0, -50.0)]), Color(0.72, 0.16, 0.12, 1.0))
		var font: Font = ThemeDB.fallback_font
		draw_string(font, Vector2(-5.0, -74.0), "!", HORIZONTAL_ALIGNMENT_LEFT, -1.0, 20, Color(0.96, 0.78, 0.62, 1.0))
	else:
		draw_circle(Vector2.ZERO, 20.0, Color(0.86, 0.78, 0.58, 1.0))
		draw_circle(Vector2.ZERO, 14.0, Color(0.52, 0.27, 0.22, 1.0))
		draw_circle(Vector2.ZERO, 8.0, Color(0.88, 0.80, 0.60, 1.0))
		draw_circle(Vector2.ZERO, 3.0, Color(0.30, 0.10, 0.10, 1.0))
	# 已装填/受击提示
	if _flash > 0.0:
		draw_circle(Vector2.ZERO, 24.0, Color(1.0, 0.95, 0.75, 0.55 * (_flash / 0.15)))
	# 生命条
	var bar_w := 40.0
	var ratio: float = clampf(hp / MAX_HP, 0.0, 1.0)
	draw_rect(Rect2(-bar_w * 0.5, -36.0, bar_w, 4.0), Color(0.08, 0.07, 0.06, 0.95))
	draw_rect(Rect2(-bar_w * 0.5, -36.0, bar_w * ratio, 4.0), Color(0.72, 0.25, 0.20, 1.0) if enemy_marker else Color(0.55, 0.70, 0.36, 1.0))
