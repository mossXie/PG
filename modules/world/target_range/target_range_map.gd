extends Node2D

## 专用靶场地图：长 5400 px（约 112.5 视觉米），玩家站在 x=900 的射击线。
## 练习靶按压缩后距离摆放（10 / 20 / 34 / 50 / 80 m）；34m 为有效射程，80m 接近最大射程。
## 另有 1 个独立跑道上的敌军标记靶（距玩家约 13m），不与练习靶/建筑贴图重叠。
## 静态地面绘制在 visibility_layer=2 上，由 StaticEnvCapture 捕获；靶子和文字属于动态层。

const TARGET_DUMMY := preload("res://modules/combat/target_dummy.gd")
const GROUND_TEXTURE := preload("res://modules/world/frontline_outpost/terrain/ground.png")
const RANGE_FONT := preload("res://core/fonts/FusionPixel12_SC.ttf")

const RANGE_WIDTH := 5400.0
const RANGE_HEIGHT := 2600.0
const PLAYER_START := Vector2(900.0, 1200.0)
const TARGET_Y := 1200.0
const TARGET_DISTANCES := [10, 20, 34, 50, 80]
const ENEMY_POSITION := Vector2(1476.0, 1450.0)

func _ready() -> void:
	texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
	_build_collision()
	_spawn_targets()
	_spawn_labels()
	queue_redraw()

func _build_collision() -> void:
	_add_wall(Vector2(RANGE_WIDTH * 0.5, 10.0), Vector2(RANGE_WIDTH, 40.0))
	_add_wall(Vector2(RANGE_WIDTH * 0.5, RANGE_HEIGHT - 10.0), Vector2(RANGE_WIDTH, 40.0))
	_add_wall(Vector2(10.0, RANGE_HEIGHT * 0.5), Vector2(40.0, RANGE_HEIGHT))
	_add_wall(Vector2(RANGE_WIDTH - 10.0, RANGE_HEIGHT * 0.5), Vector2(40.0, RANGE_HEIGHT))

func _add_wall(center: Vector2, size: Vector2) -> void:
	var body := StaticBody2D.new()
	body.position = center
	body.collision_layer = 1
	body.collision_mask = 0
	var shape := CollisionShape2D.new()
	var rect := RectangleShape2D.new()
	rect.size = size
	shape.shape = rect
	body.add_child(shape)
	add_child(body)

func _spawn_targets() -> void:
	for dist_m in TARGET_DISTANCES:
		var dummy = TARGET_DUMMY.new()
		dummy.name = "Target%dm" % int(dist_m)
		dummy.position = Vector2(PLAYER_START.x + float(dist_m) * GameConstants.PIXELS_PER_VISUAL_METER, TARGET_Y)
		dummy.enemy_marker = false
		add_child(dummy)
	var enemy = TARGET_DUMMY.new()
	enemy.name = "EnemyMarkerTarget"
	enemy.position = ENEMY_POSITION
	enemy.enemy_marker = true
	add_child(enemy)

func _spawn_labels() -> void:
	for dist_m in TARGET_DISTANCES:
		var label := Label.new()
		var text := "%dm" % int(dist_m)
		if int(dist_m) == 34:
			text += "（有效射程）"
		elif int(dist_m) == 80:
			text += "（接近极限）"
		label.text = text
		label.position = Vector2(PLAYER_START.x + float(dist_m) * GameConstants.PIXELS_PER_VISUAL_METER - 20.0, 1035.0)
		label.add_theme_font_override("font", RANGE_FONT)
		label.add_theme_font_size_override("font_size", 20)
		label.add_theme_color_override("font_color", Color(0.91, 0.84, 0.67))
		label.add_theme_color_override("font_outline_color", Color(0.04, 0.035, 0.03))
		label.add_theme_constant_override("outline_size", 4)
		label.visibility_layer = 4
		label.z_index = 6
		add_child(label)

	var enemy_label := Label.new()
	enemy_label.text = "敌军标记靶 ≈13m（恐慌测试）"
	enemy_label.position = ENEMY_POSITION + Vector2(-140.0, 104.0)
	enemy_label.add_theme_font_override("font", RANGE_FONT)
	enemy_label.add_theme_font_size_override("font_size", 18)
	enemy_label.add_theme_color_override("font_color", Color(0.95, 0.68, 0.55))
	enemy_label.add_theme_color_override("font_outline_color", Color(0.04, 0.035, 0.03))
	enemy_label.add_theme_constant_override("outline_size", 4)
	enemy_label.visibility_layer = 4
	enemy_label.z_index = 6
	add_child(enemy_label)

func _draw() -> void:
	# 地面：复用前哨地形贴图平铺，再叠加靶道色带。
	draw_texture_rect(GROUND_TEXTURE, Rect2(0.0, 0.0, RANGE_WIDTH, RANGE_HEIGHT), true, Color(0.82, 0.84, 0.79, 1.0))
	draw_rect(Rect2(120.0, 850.0, 5160.0, 700.0), Color(0.47, 0.42, 0.32, 0.26))
	draw_rect(Rect2(120.0, 850.0, 5160.0, 14.0), Color(0.16, 0.12, 0.08, 0.95))
	draw_rect(Rect2(120.0, 1536.0, 5160.0, 14.0), Color(0.16, 0.12, 0.08, 0.95))
	draw_rect(Rect2(120.0, 850.0, 14.0, 700.0), Color(0.16, 0.12, 0.08, 0.95))
	draw_rect(Rect2(5266.0, 850.0, 14.0, 700.0), Color(0.16, 0.12, 0.08, 0.95))
	# 射击线。
	draw_line(PLAYER_START, Vector2(PLAYER_START.x, 1550.0), Color(0.86, 0.74, 0.45, 0.80), 3.0, true)
	# 距离刻度线。
	for dist_m in TARGET_DISTANCES:
		var x: float = PLAYER_START.x + float(dist_m) * GameConstants.PIXELS_PER_VISUAL_METER
		draw_line(Vector2(x, 864.0), Vector2(x, 1536.0), Color(0.84, 0.77, 0.58, 0.18), 1.5, true)
	# 远端挡墙和横向靶位标记。
	draw_rect(Rect2(5200.0, 760.0, 40.0, 860.0), Color(0.20, 0.15, 0.10, 0.95))
	for dist_m in TARGET_DISTANCES:
		var x: float = PLAYER_START.x + float(dist_m) * GameConstants.PIXELS_PER_VISUAL_METER
		draw_rect(Rect2(x - 26.0, 1156.0, 52.0, 6.0), Color(0.18, 0.13, 0.09, 0.85))
	# 敌军标记靶独立的红色跑道标识，避免与练习靶重叠。
	draw_rect(Rect2(ENEMY_POSITION.x - 54.0, ENEMY_POSITION.y - 70.0, 108.0, 140.0), Color(0.35, 0.08, 0.07, 0.35))
	draw_arc(ENEMY_POSITION, 34.0, 0.0, TAU, 24, Color(0.72, 0.20, 0.16, 0.75), 2.0, true)
