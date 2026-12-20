extends Node

## 临时诊断：按类别开关 LightOccluder2D，定位视锥黑楔形伪影的来源。

const OUT_DIR := "C:/Users/Administrator/Desktop/神罚瘟疫/_preview/godot/"

var world: Node
var player: CharacterBody2D
var camera: Camera2D
var groups: Dictionary = {}

func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(OUT_DIR)
	get_tree().create_timer(120.0).timeout.connect(func() -> void: get_tree().quit(2))
	get_window().size = Vector2i(1280, 720)
	await get_tree().process_frame
	await get_tree().process_frame
	world = load("res://modules/world/world.tscn").instantiate()
	add_child(world)
	await get_tree().process_frame
	await get_tree().process_frame
	player = world.get_node("Player")
	camera = player.get_node("Camera2D")
	world.get_node("TimeControl").visible = false
	world.get_node("PauseMenu").visible = false
	player.set_physics_process(false)
	player.global_position = Vector2(96, 300)
	player.z_index = 300
	camera.position = Vector2(0, -80)
	camera.zoom = Vector2(0.70, 0.70)
	player.facing_angle = deg_to_rad(-90.0)
	player.facing_indicator.rotation = player.facing_angle
	if player.actor_body != null:
		player.actor_body.set_visual_direction(player.facing_angle)
	_set_hour(23.0)
	player._update_vision()
	var occs: Array = []
	_collect(world, occs)
	for o in occs:
		var root: Node = o
		while root.get_parent() != null and root.get_parent().name != "FrontlineOutpost":
			root = root.get_parent()
		var prefix: String = String(root.name).split("_")[0]
		groups.get_or_add(prefix, []).append(o)
	for k in groups:
		print("OCC_GROUP ", k, " ", groups[k].size())
	await _settle(10)
	await _capture("occ_all")
	var tests := [
		["occ_buildings", ["Bld"]],
		["occ_trees", ["Tree"]],
		["occ_rocks", ["Rock"]],
		["occ_camp", ["Camp"]],
		["occ_bld_tree", ["Bld", "Tree"]],
		["occ_bld_tree_rock", ["Bld", "Tree", "Rock"]],
		["occ_no_trees", ["Bld", "Rock", "Camp"]],
		["occ_no_buildings", ["Tree", "Rock", "Camp"]],
		["occ_none", []],
	]
	for t in tests:
		for k in groups:
			for o in groups[k]:
				o.visible = (k in t[1])
		await _settle(8)
		await _capture(t[0])
	print("OCC_DIAG_DONE")
	get_tree().quit(0)

func _collect(node: Node, out: Array) -> void:
	if node is LightOccluder2D:
		out.append(node)
	for ch in node.get_children():
		_collect(ch, out)

func _settle(frames: int) -> void:
	for i in range(frames):
		await get_tree().process_frame

func _set_hour(hour: float) -> void:
	var day_start: float = floorf(TimeManager.elapsed_seconds / GameConstants.SECONDS_PER_GAME_DAY) * GameConstants.SECONDS_PER_GAME_DAY
	TimeManager.elapsed_seconds = day_start + hour * 3600.0
	TimeManager.time_changed.emit()

func _capture(shot_name: String) -> void:
	player._update_vision()
	await _settle(4)
	await RenderingServer.frame_post_draw
	var img: Image = get_viewport().get_texture().get_image()
	img.save_png(OUT_DIR + shot_name + ".png")
	print("SHOT ", shot_name)
