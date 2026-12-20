extends Node

## 新地图运行时冒烟测试（开发期）：加载 world.tscn，真实物理下移动、碰撞、灯光切换、
## 建筑淡出与帧率采样。仅验证，不修改项目状态。

const WORLD_SCENE := "res://modules/world/world.tscn"

var world: Node
var player: CharacterBody2D
var camera: Camera2D

func _ready() -> void:
	get_tree().create_timer(90.0).timeout.connect(func() -> void:
		push_error("SMOKE_TIMEOUT")
		get_tree().quit(2))
	get_window().size = Vector2i(1280, 720)
	await get_tree().process_frame
	await get_tree().process_frame
	world = load(WORLD_SCENE).instantiate()
	add_child(world)
	await _frames(20)
	player = world.get_node("Player")
	camera = player.get_node("Camera2D")
	world.get_node("PauseMenu").visible = false
	print("SMOKE_CAMERA zoom=", camera.zoom, " offset=", camera.position)
	print("SMOKE_START pos=", player.global_position)
	await _frames(30)
	# move north into the command farmhouse front
	Input.action_press("move_up")
	await get_tree().create_timer(6.0).timeout
	Input.action_release("move_up")
	await _frames(20)
	print("SMOKE_AFTER_UP pos=", player.global_position, " vel=", player.velocity)
	# slide east along the facade
	Input.action_press("move_right")
	await get_tree().create_timer(2.2).timeout
	Input.action_release("move_right")
	await _frames(20)
	print("SMOKE_AFTER_RIGHT pos=", player.global_position, " vel=", player.velocity)
	# carried light toggle
	var before_light: bool = player.has_light
	_key_tap(KEY_L)
	await _frames(4)
	var after_light: bool = player.has_light
	_key_tap(KEY_L)
	await _frames(4)
	print("SMOKE_LIGHT before=", before_light, " after=", after_light, " restored=", player.has_light)
	# wheel zoom changes the camera
	var z0: float = camera.zoom.x
	var wheel := InputEventMouseButton.new()
	wheel.button_index = MOUSE_BUTTON_WHEEL_UP
	wheel.pressed = true
	Input.parse_input_event(wheel)
	await _frames(4)
	print("SMOKE_ZOOM from=", z0, " to=", camera.zoom.x)
	# building fade behind the headquarters
	player.global_position = Vector2(96, -120)
	player.velocity = Vector2.ZERO
	await get_tree().create_timer(1.2).timeout
	var faded_alpha := -1.0
	for n in get_tree().get_nodes_in_group("fade_building"):
		var vis := n.get_node_or_null("Visual")
		if vis != null and n.global_position.distance_to(Vector2(120, 40)) < 5.0:
			faded_alpha = vis.modulate.a
	print("SMOKE_FADE_ALPHA behind_hq=", faded_alpha)
	player.global_position = Vector2(96, 300)
	player.velocity = Vector2.ZERO
	camera.position = Vector2(0, -80)
	camera.zoom = Vector2(0.70, 0.70)
	await get_tree().create_timer(1.0).timeout
	# frame-time sample
	var t0 := Time.get_ticks_usec()
	var frames := 180
	for i in range(frames):
		await RenderingServer.frame_post_draw
	var elapsed := float(Time.get_ticks_usec() - t0) / 1_000_000.0
	var fps: float = float(frames) / maxf(elapsed, 0.0001)
	print("SMOKE_FPS avg=", snappedf(fps, 0.1), " over_frames=", frames, " engine=", Engine.get_frames_per_second())
	_count_nodes(world)
	print("SMOKE_COUNTS occluders=", occ_count, " lights=", light_count)
	print("SMOKE_OK")
	get_tree().quit(0)

func _frames(n: int) -> void:
	for i in range(n):
		await get_tree().process_frame

func _key_tap(keycode: int) -> void:
	var ev := InputEventKey.new()
	ev.keycode = keycode
	ev.physical_keycode = keycode
	ev.pressed = true
	Input.parse_input_event(ev)
	var rel := InputEventKey.new()
	rel.keycode = keycode
	rel.physical_keycode = keycode
	rel.pressed = false
	Input.parse_input_event(rel)

var occ_count := 0
var light_count := 0

func _count_nodes(node: Node) -> void:
	if node is LightOccluder2D:
		occ_count += 1
	if node is PointLight2D:
		light_count += 1
	for ch in node.get_children():
		_count_nodes(ch)
