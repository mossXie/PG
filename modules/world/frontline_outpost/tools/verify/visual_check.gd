extends Node

## 自动截图验收脚本（仅开发期使用）：
## 临时把 main_scene 指向本场景，逐帧渲染 world.tscn，输出
## 出生点/营地/农舍/谷仓/焚毁农舍/教堂/南门/瞭望塔的昼夜截图和全图俯瞰。
## 完成后把 project.godot 的 main_scene 改回 main_menu.tscn。

const OUT_DIR := "C:/Users/Administrator/Desktop/神罚瘟疫/_preview/godot/"
const WORLD_SCENE := "res://modules/world/world.tscn"
const DEFAULT_OFFSET := Vector2(0, -80)
const DEFAULT_ZOOM := 0.70

var world: Node
var player: CharacterBody2D
var camera: Camera2D
var vision_filter: CanvasItem
var time_control: CanvasLayer
var pause_menu: CanvasLayer

func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(OUT_DIR)
	get_tree().create_timer(180.0).timeout.connect(func() -> void:
		push_error("visual_check watchdog timeout")
		get_tree().quit(2))
	get_window().size = Vector2i(1280, 720)
	await get_tree().process_frame
	await get_tree().process_frame
	var pack: PackedScene = load(WORLD_SCENE)
	world = pack.instantiate()
	add_child(world)
	await get_tree().process_frame
	await get_tree().process_frame
	player = world.get_node("Player")
	camera = player.get_node("Camera2D")
	vision_filter = world.get_node("VisionFilter")
	time_control = world.get_node("TimeControl")
	pause_menu = world.get_node("PauseMenu")
	time_control.visible = false
	pause_menu.visible = false
	player.set_physics_process(false)
	await _settle(24)
	# ---- main gameplay views (vision filter + default scene framing) ----
	await _shot("spawn_day", Vector2(96, 300), -90.0, 12.0, DEFAULT_ZOOM, DEFAULT_OFFSET)
	await _shot("spawn_dawn", Vector2(96, 300), -90.0, 6.6, DEFAULT_ZOOM, DEFAULT_OFFSET)
	await _shot("spawn_night", Vector2(96, 300), -90.0, 23.0, DEFAULT_ZOOM, DEFAULT_OFFSET)
	await _shot("camp_day", Vector2(120, 560), -32.0, 12.0, DEFAULT_ZOOM, DEFAULT_OFFSET)
	await _shot("camp_night", Vector2(120, 560), -32.0, 23.0, DEFAULT_ZOOM, DEFAULT_OFFSET)
	await _shot("forge_night", Vector2(450, 610), -22.0, 23.0, DEFAULT_ZOOM, DEFAULT_OFFSET)
	await _shot("tents_day", Vector2(270, 650), -22.0, 12.0, DEFAULT_ZOOM, DEFAULT_OFFSET)
	await _shot("tents_night", Vector2(270, 650), -22.0, 23.0, DEFAULT_ZOOM, DEFAULT_OFFSET)
	await _shot("south_gate_day", Vector2(100, 1020), -90.0, 12.5, DEFAULT_ZOOM, DEFAULT_OFFSET)
	await _shot("south_gate_night", Vector2(100, 1020), -90.0, 23.0, DEFAULT_ZOOM, DEFAULT_OFFSET)
	await _shot("well_day", Vector2(430, 950), 141.0, 11.5, DEFAULT_ZOOM, DEFAULT_OFFSET)
	await _shot("watchtower_night", Vector2(960, 990), -41.0, 23.0, DEFAULT_ZOOM, DEFAULT_OFFSET)
	# ---- wide framing views for reviewing the main landmarks ----
	await _shot("barn_day", Vector2(-680, -40), -140.0, 13.0, 0.48, Vector2(0, -20))
	await _shot("barn_night", Vector2(-680, -40), -140.0, 23.0, 0.48, Vector2(0, -20))
	await _shot("ruin_day", Vector2(740, -70), -50.0, 13.0, 0.50, Vector2(0, -20))
	await _shot("ruin_night", Vector2(740, -70), -50.0, 23.0, 0.50, Vector2(0, -20))
	await _shot("chapel_day", Vector2(-190, -1025), -90.0, 11.0, 0.50, Vector2.ZERO)
	await _shot("chapel_night", Vector2(-190, -1025), -90.0, 23.0, 0.50, Vector2.ZERO)
	await _shot("cottage_day", Vector2(90, 960), -90.0, 11.0, 0.56, Vector2(0, -20))
	# ---- UI visible, as the player sees it ----
	time_control.visible = true
	await _shot("ui_spawn_day", Vector2(96, 300), -90.0, 12.0, DEFAULT_ZOOM, DEFAULT_OFFSET)
	time_control.visible = false
	# ---- map overviews (filter + UI hidden) ----
	vision_filter.visible = false
	await _shot("overview_day", Vector2(0, 250), -90.0, 12.0, 0.175, Vector2.ZERO)
	await _shot("overview_night_raw", Vector2(0, 250), -90.0, 23.0, 0.175, Vector2.ZERO)
	await _shot("overview_center_day", Vector2(50, 400), -90.0, 12.0, 0.36, Vector2.ZERO)
	await _shot("overview_north_day", Vector2(-100, -900), -90.0, 12.0, 0.48, Vector2.ZERO)
	await _shot("overview_south_day", Vector2(100, 1250), -90.0, 12.0, 0.48, Vector2.ZERO)
	print("VISUAL_CHECK_DONE")
	await get_tree().process_frame
	get_tree().quit(0)

func _settle(frames: int = 6) -> void:
	for i in range(frames):
		await get_tree().process_frame

func _set_hour(hour: float) -> void:
	var day_start: float = floorf(TimeManager.elapsed_seconds / GameConstants.SECONDS_PER_GAME_DAY) * GameConstants.SECONDS_PER_GAME_DAY
	TimeManager.elapsed_seconds = day_start + hour * 3600.0
	TimeManager.time_changed.emit()

func _set_view(pos: Vector2, face_deg: float, zoom: float, cam_offset: Vector2) -> void:
	player.global_position = pos
	player.z_index = int(pos.y)
	camera.position = cam_offset
	camera.zoom = Vector2(zoom, zoom)
	player.facing_angle = deg_to_rad(face_deg)
	player.facing_indicator.rotation = player.facing_angle
	if player.actor_body != null:
		player.actor_body.set_visual_direction(player.facing_angle)

func _shot(shot_name: String, pos: Vector2, face_deg: float, hour: float, zoom: float, cam_offset: Vector2) -> void:
	_set_view(pos, face_deg, zoom, cam_offset)
	_set_hour(hour)
	player._update_vision()
	await _settle(10)
	player._update_vision()
	await _settle(6)
	await RenderingServer.frame_post_draw
	var img: Image = get_viewport().get_texture().get_image()
	img.save_png(OUT_DIR + shot_name + ".png")
	print("SHOT ", shot_name, " ", img.get_size())
