extends Node

## W01 枪械瞄准/开火/装填/距离精度 + C01 刺刀 + 其他冷兵器 + 恐慌/装填自动验收。
## 使用专用靶场地图；临时把 project.godot 的 run/main_scene 指向本场景，非 headless 运行。

const RANGE_SCENE := "res://modules/world/target_range/target_range.tscn"
const OUT_DIR := "C:/Users/Administrator/Desktop/神罚瘟疫/visual_check/combat/"

var _world: Node
var _hud: Node
var _player: Node2D
var _crosshair: Control
var _reload_box: HBoxContainer
var _reload_label: Label
var _practice_targets: Array = []
var _targets: Dictionary = {}
var _enemy_marker: Node2D
var _enemy_home: Vector2
var _failures: Array = []
var _passes: int = 0
var _near_radius: float = 0.0
var _w01_lag_tau: float = 0.0

func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(OUT_DIR)
	get_tree().create_timer(240.0).timeout.connect(func() -> void:
		push_error("COMBAT_CHECK_TIMEOUT")
		get_tree().quit(2))
	get_window().size = Vector2i(1280, 720)
	await _frames(3)
	_world = load(RANGE_SCENE).instantiate()
	add_child(_world)
	await _frames(30)
	_hud = _world.get_node("HUD")
	_player = _world.get_node("Player")
	_crosshair = _hud.get("_crosshair")
	_reload_box = _hud.get("_reload_box")
	_reload_label = _hud.get("_reload_label")
	for dist_m in [10, 20, 34, 50, 80]:
		var node: Node2D = _world.get_node_or_null("RangeMap/Target%dm" % int(dist_m))
		if node != null:
			_targets[dist_m] = node
			_practice_targets.append(node)
	_enemy_marker = _world.get_node_or_null("RangeMap/EnemyMarkerTarget")
	if _enemy_marker != null:
		_enemy_home = _enemy_marker.position
	await _frames(6)

	# ---- 靶场与基线 ----
	_check(ResourceLoader.exists(RANGE_SCENE), "target_range_scene_exists")
	_check(_practice_targets.size() == 5, "target_range_has_5_practice_targets", str(_practice_targets.size()))
	for dist_m in [10, 20, 34, 50, 80]:
		var node: Node2D = _targets.get(dist_m)
		var expected_x: float = 900.0 + float(dist_m) * GameConstants.PIXELS_PER_VISUAL_METER
		_check(node != null and absf(node.global_position.x - expected_x) < 1.0 \
			and absf(node.global_position.y - 1200.0) < 1.0,
			"target_%dm_position" % int(dist_m),
			("%s" % (node.global_position if node != null else Vector2.ZERO)))
	_check(_enemy_marker != null and _enemy_marker.is_in_group("enemy") and bool(_enemy_marker.get("enemy_marker")),
		"enemy_marker_group_and_flag")
	_check(get_tree().get_nodes_in_group("enemy").size() == 1, "one_enemy_marker", str(get_tree().get_nodes_in_group("enemy").size()))
	_check(_enemy_marker != null \
		and absf(_enemy_marker.global_position.distance_to(_player.global_position) / GameConstants.PIXELS_PER_VISUAL_METER - 13.0) < 1.0,
		"enemy_marker_distance_about_13m", "%.2f" % (_enemy_marker.global_position.distance_to(_player.global_position) / GameConstants.PIXELS_PER_VISUAL_METER))
	var min_enemy_target_gap: float = 1e9
	for target in _practice_targets:
		min_enemy_target_gap = minf(min_enemy_target_gap, target.global_position.distance_to(_enemy_marker.global_position))
	_check(min_enemy_target_gap > 100.0, "enemy_marker_no_overlap_with_practice_targets", "%.1f px" % min_enemy_target_gap)
	_check(InventoryManager.find_first_slot("C07") >= 0 and InventoryManager.find_first_slot("C19") >= 0 \
		and InventoryManager.find_first_slot("C34") >= 0 and InventoryManager.find_first_slot("C30") >= 0 \
		and InventoryManager.get_item_count("D05") >= 20, "target_range_test_loadout")
	_check(TimeManager.get_hour() == 12, "target_range_noon", str(TimeManager.get_hour()))
	_check(_player.has_active_weapon() and _player.get_reticle_style() == "gun", "starter_gun_active")
	_check(InventoryManager.get_weapon_loaded("weapon_main"), "starter_gun_loaded")
	_check(_crosshair != null and _reload_box != null and _reload_label != null, "combat_hud_nodes")
	_check(get_tree().get_first_node_in_group("cursor_manager") != null, "cursor_manager_autoload")
	_check(ResourceLoader.exists("res://assets/ui/cursors/cursor_arrow.png") \
		and ResourceLoader.exists("res://assets/ui/cursors/cursor_hand.png"), "custom_cursor_assets")
	_check(_hud.get("_bars").has("panic"), "hud_has_panic_bar")
	_check(Input.mouse_mode == Input.MOUSE_MODE_VISIBLE and not _crosshair.visible, "idle_shows_custom_mouse_not_reticle")
	# 让角色面向靶道，便于截图看清 10m 靶与敌军标记靶。
	get_viewport().warp_mouse(Vector2(920.0, 360.0))
	_send_mouse_motion(Vector2(920.0, 360.0), Vector2.ZERO)
	await _frames(8)
	await _seconds(0.35)
	await _shot("00_target_range_start")

	# ---- 恐慌的“距离压力上限”：50→0、10→100；纪律越高压得越低 ----
	BodyManager.set_skill("discipline", 1.0)
	_check(absf(BodyManager.get_enemy_panic_cap(10.0) - 100.0) < 0.01, "panic_cap_10m_discipline1_is_100",
		"%.1f" % BodyManager.get_enemy_panic_cap(10.0))
	_check(absf(BodyManager.get_enemy_panic_cap(30.0) - 50.0) < 0.01, "panic_cap_30m_discipline1_is_50",
		"%.1f" % BodyManager.get_enemy_panic_cap(30.0))
	_check(absf(BodyManager.get_enemy_panic_cap(50.0) - 0.0) < 0.01, "panic_cap_50m_is_0",
		"%.1f" % BodyManager.get_enemy_panic_cap(50.0))
	BodyManager.set_skill("discipline", 10.0)
	_check(absf(BodyManager.get_enemy_panic_cap(10.0) - 10.0) < 0.01, "panic_cap_10m_discipline10_is_10",
		"%.1f" % BodyManager.get_enemy_panic_cap(10.0))
	BodyManager.set_skill("discipline", 1.0)
	var forty_m_position: Vector2 = _player.global_position + Vector2(40.0 * GameConstants.PIXELS_PER_VISUAL_METER, 0.0)
	_enemy_marker.global_position = forty_m_position
	BodyManager.panic = 60.0
	await _seconds(1.0)
	_check(BodyManager.panic > 60.0 and BodyManager.panic > BodyManager.get_enemy_panic_cap(40.0),
		"other_panic_can_exceed_enemy_distance_cap", "total=%.2f cap=%.2f" % [BodyManager.panic, BodyManager.get_enemy_panic_cap(40.0)])
	_check(BodyManager.enemy_pressure_panic <= BodyManager.get_enemy_panic_cap(40.0) + 0.05,
		"enemy_pressure_component_respects_cap", "%.2f" % BodyManager.enemy_pressure_panic)
	BodyManager.panic = 0.0
	BodyManager.enemy_pressure_panic = 80.0
	await _seconds(1.0)
	_check(BodyManager.enemy_pressure_panic < 80.0 and BodyManager.enemy_pressure_panic > 25.0,
		"enemy_pressure_falls_slowly_to_new_cap", "%.2f" % BodyManager.enemy_pressure_panic)
	BodyManager.enemy_pressure_panic = 0.0
	BodyManager.panic = 0.0
	_enemy_far()
	await _frames(4)

	# 靶场期间把敌军标记靶移远，先做不涉及恐慌的枪械/装填测试。
	_enemy_far()
	BodyManager.panic = 0.0
	BodyManager.fatigue = 0.0
	BodyManager.stress_load = 0.0
	await _frames(6)
	_check(BodyManager.get_nearest_enemy_distance_m() > 900.0, "enemy_moved_far_for_safe_tests",
		"%.0f" % BodyManager.get_nearest_enemy_distance_m())

	# 未按住右键：左键不会开火，系统鼠标可见，准心隐藏。
	var hp_gun_before: float = float(_targets[10].get("hp"))
	await _send_click_on(_targets[10])
	await _frames(4)
	_check(float(_targets[10].get("hp")) == hp_gun_before and InventoryManager.get_weapon_loaded("weapon_main"),
		"left_click_without_aim_does_not_fire")

	# ---- 右键瞄准：准心、系统鼠标、视锥、视线 ----
	var base_radius: float = float(_player.call("get_current_clear_radius"))
	var base_half_fov: float = float(_player.call("get_current_half_fov"))
	Input.action_press("aim")
	await _frames(5)
	_check(bool(_player.call("is_aiming")) and _crosshair.visible, "rmb_shows_reticle")
	_check(Input.mouse_mode == Input.MOUSE_MODE_HIDDEN, "aim_hides_system_cursor")
	var early_blend: float = float(_player.call("get_aim_vision_blend"))
	_check(early_blend > 0.0 and early_blend < 0.9, "aim_vision_blend_smooth_start", "%.2f" % early_blend)
	await _seconds(1.2)
	_check(float(_player.call("get_aim_vision_blend")) > 0.9, "aim_vision_blend_reaches_1")
	_check(float(_player.call("get_current_clear_radius")) > base_radius * 6.0, "aim_vision_distance_much_farther",
		"%.0f -> %.0f" % [base_radius, float(_player.call("get_current_clear_radius"))])
	_check(float(_player.call("get_current_half_fov")) < base_half_fov - 15.0, "aim_fov_narrowed",
		"%.1f -> %.1f" % [base_half_fov, float(_player.call("get_current_half_fov"))])

	# 小点实时跟鼠标、圆与人物朝向慢慢追上；圆心大小 = 当前最大散布在瞄准距离上的半径。
	await _aim_at(_targets[10], 1.0)
	var dot_settled: Vector2 = get_viewport().get_mouse_position()
	var aim_settled: Vector2 = _player.call("get_aim_point_screen")
	_check(aim_settled.distance_to(dot_settled) < 6.0, "reticle_circle_settles_on_dot",
		"%.2f px" % aim_settled.distance_to(dot_settled))
	var spread_now: float = float(_player.call("get_crosshair_spread_deg"))
	var aim_dist_px: float = _player.call("get_aim_point_world").distance_to(_player.global_position)
	var zoom_now: float = (_player.get_node("Camera2D") as Camera2D).zoom.x
	var expected_radius: float = tan(deg_to_rad(spread_now)) * aim_dist_px * zoom_now
	_check(absf(float(_player.call("get_reticle_radius_px")) - expected_radius) < 0.05 \
		or expected_radius < 0.1, "circle_radius_equals_spread_radius",
		"%.2f vs %.2f" % [float(_player.call("get_reticle_radius_px")), expected_radius])
	_near_radius = float(_player.call("get_reticle_radius_px"))

	var lag_target: Vector2 = dot_settled + Vector2(0.0, -200.0)
	var settled_spread: float = float(_player.call("get_crosshair_spread_deg"))
	get_viewport().warp_mouse(lag_target)
	_send_mouse_motion(lag_target, Vector2(0.0, -200.0))
	await _seconds(0.12)
	var dot_lag: Vector2 = get_viewport().get_mouse_position()
	var aim_lag: Vector2 = _player.call("get_aim_point_screen")
	_check(aim_lag.distance_to(dot_lag) > 4.0, "outer_circle_lags_behind_dot",
		"%.1f px" % aim_lag.distance_to(dot_lag))
	_check(float(_player.call("get_crosshair_spread_deg")) > settled_spread + 0.1, "turning_adds_aim_spread",
		"%.2f -> %.2f" % [settled_spread, float(_player.call("get_crosshair_spread_deg"))])
	var mouse_world_angle: float = (_player.get_global_mouse_position() - _player.global_position).angle()
	var facing_lag_deg: float = absf(rad_to_deg(angle_difference(float(_player.get_facing_angle()), mouse_world_angle)))
	_check(facing_lag_deg > 3.0, "body_facing_lags_turning", "%.1f deg" % facing_lag_deg)
	await _seconds(1.4)
	dot_lag = get_viewport().get_mouse_position()
	aim_lag = _player.call("get_aim_point_screen")
	_check(aim_lag.distance_to(dot_lag) < 8.0, "outer_circle_catches_up_to_dot",
		"%.1f px" % aim_lag.distance_to(dot_lag))
	_check(float(_player.call("get_aim_lag_tau")) > 0.1 and float(_player.call("get_body_turn_tau")) > 0.05,
		"weapon_weight_handling_aim_lag_profile",
		"aim=%.2f body=%.2f" % [float(_player.call("get_aim_lag_tau")), float(_player.call("get_body_turn_tau"))])
	_w01_lag_tau = float(_player.call("get_aim_lag_tau"))

	# 面板/暂停：隐藏准心并恢复系统鼠标，关闭后若仍按住右键则恢复。
	_hud.call("open_panel", "inventory")
	await _frames(6)
	_check(not _crosshair.visible and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "inventory_hides_reticle_restores_mouse")
	_hud.call("close_panel")
	await _frames(6)
	_check(_crosshair.visible and Input.mouse_mode == Input.MOUSE_MODE_HIDDEN, "reticle_returns_after_inventory")
	var pause_menu: Node = _world.get_node("PauseMenu")
	pause_menu.call("open_menu")
	await _frames(4)
	_check(not _crosshair.visible and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "pause_hides_reticle_restores_mouse")
	pause_menu.call("close_menu")
	await _frames(4)
	_check(_crosshair.visible, "reticle_returns_after_pause")

	# ---- 瞄准镜头随鼠标边缘拖出远方靶子 ----
	await _aim_at(_targets[10], 0.4)
	var vp_size: Vector2 = get_viewport().get_visible_rect().size
	get_viewport().warp_mouse(Vector2(vp_size.x - 4.0, vp_size.y * 0.5))
	_send_mouse_motion(Vector2(vp_size.x - 4.0, vp_size.y * 0.5), Vector2(40.0, 0.0))
	await _seconds(2.6)
	_check(float(_player.call("get_aim_camera_offset").x) > 1200.0, "aim_camera_pans_when_mouse_at_edge",
		"%.0f" % float(_player.call("get_aim_camera_offset").x))
	await _frames(4)
	var far_screen: Vector2 = _screen_of(_targets[80])
	_check(far_screen.x > 0.0 and far_screen.x < vp_size.x and far_screen.y > 0.0 and far_screen.y < vp_size.y,
		"far_target_visible_after_camera_pan", str(far_screen))
	get_viewport().warp_mouse(far_screen)
	_send_mouse_motion(far_screen, Vector2.ZERO)
	await _frames(3)
	await _seconds(1.5)
	var far_radius: float = float(_player.call("get_reticle_radius_px"))
	var far_aim_dist: float = float(_player.call("get_aim_distance_m"))
	_check(far_aim_dist > 70.0 and far_aim_dist < 90.0, "far_aim_distance_about_80m", "%.1f m" % far_aim_dist)
	_check(far_radius > _near_radius * 3.0, "circle_grows_with_distance", "%.1f -> %.1f" % [_near_radius, far_radius])
	var far_damage_mult: float = float(_player.call("_get_distance_damage_multiplier", 80.0))
	var far_spread_mult: float = float(_player.call("_get_distance_spread_multiplier"))
	_check(far_damage_mult < 0.65, "distance_reduces_bullet_damage", "%.2f" % far_damage_mult)
	_check(far_spread_mult > 1.7, "distance_degrades_ballistic_accuracy", "%.2f" % far_spread_mult)
	_check(float(_player.call("get_aim_camera_offset").x) > 1200.0, "aim_camera_keeps_offset_while_mouse_inside")
	await _shot("05_aim_80m")
	var vision_cam: Camera2D = _player.get_node("Camera2D") as Camera2D
	var vision_filter_node: Polygon2D = _world.get_node("VisionFilter") as Polygon2D
	_check(vision_filter_node.global_position.distance_to(vision_cam.get_screen_center_position()) < 1.0,
		"vision_filter_follows_camera_offset_center",
		"%s vs %s" % [vision_filter_node.global_position, vision_cam.get_screen_center_position()])
	if vision_filter_node.material is ShaderMaterial:
		var vision_mat: ShaderMaterial = vision_filter_node.material as ShaderMaterial
		var shader_cam_center: Vector2 = vision_mat.get_shader_parameter("camera_world_pos")
		_check(shader_cam_center.distance_to(vision_cam.get_screen_center_position()) < 1.0,
			"vision_shader_camera_center_follows_offset", "%s" % shader_cam_center)
	Input.action_release("aim")
	await _seconds(2.4)
	_check(float(_player.call("get_aim_camera_offset").length()) < 30.0, "aim_camera_returns_after_release",
		"%.1f" % float(_player.call("get_aim_camera_offset").length()))
	_check(not _crosshair.visible and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "release_aim_restores_mouse")

	# ---- 近距离瞄准开火（5m，保证命中）----
	_player.global_position = _targets[10].global_position + Vector2(-240.0, 0.0)
	_player.velocity = Vector2.ZERO
	await _frames(6)
	Input.action_press("aim")
	await _frames(4)
	await _aim_at(_targets[10], 1.0)
	await _shot("02_aim_5m")
	var hp0: float = float(_targets[10].get("hp"))
	var d05_before_fire: int = InventoryManager.get_item_count("D05")
	await _send_click_on(_targets[10])
	await _frames(2)
	await _shot("03_gun_fired")
	await _frames(4)
	_check(float(_targets[10].get("hp")) < hp0, "gun_hit_target", "%.0f -> %.0f" % [hp0, float(_targets[10].get("hp"))])
	_check(not InventoryManager.get_weapon_loaded("weapon_main"), "shot_unloads_weapon")
	_check(InventoryManager.get_item_count("D05") == d05_before_fire, "shot_does_not_consume_ammo_until_reload")
	Input.action_release("aim")
	await _frames(4)

	# ---- 装填：8 秒基础、装填中移动、状态实时改变并显示 ----
	var d05_reload: int = InventoryManager.get_item_count("D05")
	await _send_key(KEY_R)
	await _frames(5)
	_check(bool(_player.call("is_reloading")), "reload_starts_with_r")
	_check(InventoryManager.get_item_count("D05") == d05_reload - 1, "reload_consumes_paper_cartridge")
	_check(absf(float(_player.call("get_reload_effective_total_seconds")) - 8.0) < 0.15, "reload_base_is_8_seconds",
		"%.2f" % float(_player.call("get_reload_effective_total_seconds")))
	_check(_reload_box.visible and _reload_label != null and _reload_label.text.contains("装填"), "reload_bar_visible_with_label",
		_reload_label.text if _reload_label != null else "")
	var progress_a: float = float(_player.call("get_reload_progress"))
	var reload_pos: Vector2 = _player.global_position
	Input.action_press("move_left")
	await _seconds(0.22)
	Input.action_release("move_left")
	await _frames(2)
	_check(bool(_player.call("is_reloading")) \
		and _player.global_position.distance_to(reload_pos) > 1.0, "can_move_while_reloading")
	await _seconds(0.25)
	var progress_b: float = float(_player.call("get_reload_progress"))
	_check(progress_b > progress_a, "reload_progress_advances", "%.3f -> %.3f" % [progress_a, progress_b])
	await _shot("04_reloading")
	# 装填中状态变化：疲劳/应激/恐慌应实时改变有效装填时间并出现在标签上。
	BodyManager.fatigue = 60.0
	BodyManager.stress_load = 35.0
	BodyManager.panic = 50.0
	await _frames(4)
	var conditioned_total: float = float(_player.call("get_reload_effective_total_seconds"))
	var status_text: String = String(_player.call("get_reload_status_text"))
	_check(conditioned_total > 9.5 and conditioned_total < 12.0, "reload_time_changes_live_with_conditions",
		"%.2f" % conditioned_total)
	_check(status_text.contains("疲劳") and status_text.contains("应激") and status_text.contains("恐慌"),
		"reload_status_text_lists_conditions", status_text)
	_check(BodyManager.get_aim_spread_penalty_deg() > 0.5, "fatigue_stress_panic_add_aim_spread",
		"%.2f deg" % BodyManager.get_aim_spread_penalty_deg())
	await _frames(3)
	_check(_reload_label.text.contains("疲劳") and _reload_label.text.contains("应激") and _reload_label.text.contains("恐慌"),
		"reload_label_shows_conditions", _reload_label.text)
	BodyManager.fatigue = 0.0
	BodyManager.stress_load = 0.0
	BodyManager.panic = 0.0
	await _frames(3)
	_player.set("_reload_progress", 0.97)
	await _seconds(0.45)
	_check(not bool(_player.call("is_reloading")) and InventoryManager.get_weapon_loaded("weapon_main"),
		"reload_completes_and_loads_weapon")
	await _frames(3)
	_check(not _reload_box.visible, "reload_bar_hides_after_completion")

	# ---- 应激爆发：缩短装填 2—3 秒；高纪律时无失手风险 ----
	_enemy_far()
	BodyManager.set_skill("discipline", 8.0)
	BodyManager.fatigue = 0.0
	BodyManager.stress_load = 0.0
	BodyManager.panic = 0.0
	InventoryManager.set_weapon_loaded("weapon_main", false)
	await _frames(3)
	BodyManager.stress_burst_remaining = 120.0
	await _send_key(KEY_R)
	await _frames(4)
	_check(bool(_player.call("is_reloading")) and absf(float(_player.call("get_reload_effective_total_seconds")) - 5.5) < 0.2,
		"stress_burst_shortens_reload_by_2_5s", "%.2f" % float(_player.call("get_reload_effective_total_seconds")))
	BodyManager.stress_burst_remaining = 0.0
	await _frames(3)
	_check(absf(float(_player.call("get_reload_effective_total_seconds")) - 8.0) < 0.2,
		"reload_time_tracks_burst_end_live", "%.2f" % float(_player.call("get_reload_effective_total_seconds")))
	_player.set("_reload_progress", 0.97)
	await _seconds(0.45)
	_check(InventoryManager.get_weapon_loaded("weapon_main"), "stress_burst_reload_finishes")
	BodyManager.set_skill("discipline", 1.0)
	_check(absf(BodyManager.get_reload_failure_chance() - 0.35) < 0.001, "discipline_1_failure_chance_35pct",
		"%.2f" % BodyManager.get_reload_failure_chance())
	BodyManager.set_skill("discipline", 8.0)
	_check(is_zero_approx(BodyManager.get_reload_failure_chance()), "discipline_8_failure_chance_zero",
		"%.2f" % BodyManager.get_reload_failure_chance())
	BodyManager.set_skill("discipline", 1.0)
	# 真实概率路径：反复掷一次装填失手，确认 +1—3 秒惩罚会出现。
	var penalty_seen: bool = false
	for i in range(60):
		_player.set("_reload_failure_penalty", 0.0)
		_player.set("_reload_burst_roll_done", false)
		_player.call("_roll_stress_burst_reload_failure")
		var penalty: float = float(_player.get("_reload_failure_penalty"))
		if penalty > 0.0:
			penalty_seen = penalty >= 1.0 and penalty <= 3.0
			break
	_check(penalty_seen, "stress_burst_failure_penalty_is_1_to_3s")
	_player.set("_reload_failure_penalty", 0.0)
	_player.set("_reload_burst_roll_done", false)

	# ---- 刺刀装枪：F 在射击/刺刀模式间切换，左键刺击 ----
	_enemy_far()
	var c01_idx: int = InventoryManager.find_first_slot("C01")
	_check(c01_idx >= 0 and InventoryManager.attach_bayonet_from_container("backpack", c01_idx), "attach_bayonet_from_backpack")
	await _frames(6)
	_check(InventoryManager.is_bayonet_attached() and _player.get_reticle_style() == "gun", "attached_bayonet_starts_in_firearm_mode")
	var target1: Node2D = _targets[20]
	_player.global_position = target1.global_position + Vector2(-88.0, 0.0)
	_player.velocity = Vector2.ZERO
	await _frames(6)
	Input.action_press("aim")
	await _frames(4)
	await _aim_at(target1, 0.8)
	var hp_before_f_toggle: float = float(target1.get("hp"))
	await _send_key(KEY_F)
	await _frames(4)
	_check(bool(_player.call("is_bayonet_mode")) and _player.get_reticle_style() == "thrust", "f_switches_to_bayonet_mode")
	_check(absf(float(target1.get("hp")) - hp_before_f_toggle) < 0.01, "f_toggle_does_not_attack")
	await _shot("06_bayonet_thrust_aim")
	await _send_click_on(target1)
	await _frames(4)
	_check(float(target1.get("hp")) < hp_before_f_toggle, "bayonet_mode_left_click_thrust_damages_target",
		"%.0f -> %.0f" % [hp_before_f_toggle, float(target1.get("hp"))])
	await _send_key(KEY_F)
	await _frames(4)
	_check(not bool(_player.call("is_bayonet_mode")) and _player.get_reticle_style() == "gun", "f_switches_back_to_firearm_mode")
	Input.action_release("aim")
	await _frames(4)

	# 卸下刺刀、Q 切到手持刺刀；F 可在刺刀与主武器之间切换。
	InventoryManager.detach_bayonet()
	await _frames(4)
	InventoryManager.cycle_active_weapon()
	await _frames(6)
	_check(InventoryManager.get_active_weapon_slot() == "weapon_secondary" and _player.get_reticle_style() == "thrust",
		"q_switches_to_held_bayonet_thrust")
	Input.action_press("aim")
	await _frames(4)
	await _seconds(0.1)
	_check(_crosshair.visible, "held_bayonet_reticle_visible_while_aiming")
	await _shot("07_held_bayonet_thrust_aim")
	Input.action_release("aim")
	await _frames(3)
	await _send_key(KEY_F)
	await _frames(4)
	_check(InventoryManager.get_active_weapon_slot() == "weapon_main", "f_on_held_bayonet_returns_to_main_weapon")

	# ---- 其他冷兵器：双模式用 X 切换，单模式保持不变 ----
	var c07_idx: int = InventoryManager.find_first_slot("C07")
	_check(c07_idx >= 0 and InventoryManager.hold_melee_from_container("backpack", c07_idx), "hold_sword_c07")
	await _frames(6)
	_check(_player.get_reticle_style() == "slash", "c07_default_slash")
	_check(float(_player.call("get_aim_lag_tau")) < _w01_lag_tau, "lighter_handier_sword_lags_less",
		"%.2f < %.2f" % [float(_player.call("get_aim_lag_tau")), _w01_lag_tau])
	Input.action_press("aim")
	await _frames(4)
	await _shot("08_sword_slash_aim")
	await _send_key(KEY_X)
	await _frames(4)
	_check(_player.get_reticle_style() == "thrust", "x_switches_c07_to_thrust")
	_player.global_position = target1.global_position + Vector2(-60.0, 0.0)
	_player.velocity = Vector2.ZERO
	await _frames(6)
	await _aim_at(target1, 0.6)
	await _shot("09_sword_thrust_aim")
	var hp_before_sword: float = float(target1.get("hp"))
	await _send_click_on(target1)
	await _frames(4)
	_check(float(target1.get("hp")) < hp_before_sword, "sword_thrust_left_click_damages_target",
		"%.0f -> %.0f" % [hp_before_sword, float(target1.get("hp"))])
	Input.action_release("aim")
	await _frames(3)
	await _send_key(KEY_X)
	await _frames(3)
	_check(_player.get_reticle_style() == "slash", "x_switches_back_to_slash")

	var c19_idx: int = InventoryManager.find_first_slot("C19")
	_check(c19_idx >= 0 and InventoryManager.hold_melee_from_container("backpack", c19_idx), "hold_slash_only_saber")
	await _frames(6)
	_check(_player.get_reticle_style() == "slash", "c19_starts_slash")
	await _send_key(KEY_X)
	await _frames(3)
	_check(_player.get_reticle_style() == "slash", "x_noop_for_slash_only_c19")
	var c34_idx: int = InventoryManager.find_first_slot("C34")
	_check(c34_idx >= 0 and InventoryManager.hold_melee_from_container("backpack", c34_idx), "hold_thrust_only_dagger")
	await _frames(6)
	_check(_player.get_reticle_style() == "thrust", "c34_starts_thrust")
	await _send_key(KEY_X)
	await _frames(3)
	_check(_player.get_reticle_style() == "thrust", "x_noop_for_thrust_only_c34")

	# ---- 恐慌对近战（方案 A）：刺/劈偏移、攻速、伤害；应激爆发狂乱 ----
	BodyManager.panic = 100.0
	_check(absf(float(_player.call("get_melee_panic_jitter_deg", "thrust")) - 8.0) < 0.01,
		"panic_melee_thrust_jitter_8deg", "%.1f" % float(_player.call("get_melee_panic_jitter_deg", "thrust")))
	_check(absf(float(_player.call("get_melee_panic_jitter_deg", "slash")) - 3.0) < 0.01,
		"panic_melee_slash_jitter_3deg", "%.1f" % float(_player.call("get_melee_panic_jitter_deg", "slash")))
	_check(absf(float(_player.call("get_melee_panic_cooldown_multiplier")) - 1.2) < 0.01,
		"panic_melee_cooldown_plus_20pct", "%.2f" % float(_player.call("get_melee_panic_cooldown_multiplier")))
	_check(absf(float(_player.call("get_melee_panic_damage_multiplier")) - 0.9) < 0.01,
		"panic_melee_damage_minus_10pct", "%.2f" % float(_player.call("get_melee_panic_damage_multiplier")))
	BodyManager.stress_burst_remaining = 120.0
	_check(BodyManager.get_melee_multiplier() > 1.1, "stress_burst_frenzy_melee_speed_buff",
		"%.2f" % BodyManager.get_melee_multiplier())
	BodyManager.stress_burst_remaining = 0.0
	BodyManager.panic = 0.0

	# ---- 恐慌：受伤增长、应激爆发降低、安全恢复、敌人距离与纪律免疫 ----
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	_player.global_position = Vector2(900.0, 1200.0)
	_player.velocity = Vector2.ZERO
	await _frames(8)
	_enemy_far()
	BodyManager.set_skill("discipline", 1.0)
	await _frames(2)
	BodyManager.panic = 0.0
	BodyManager.hp = 100.0
	BodyManager.apply_damage(8.0, "bullet")
	_check(BodyManager.panic > 0.5, "injury_increases_panic", "%.2f" % BodyManager.panic)
	BodyManager.hp = 100.0
	BodyManager.panic = 80.0
	BodyManager.stress_load = 0.0
	BodyManager.stress_burst_remaining = 0.0
	var burst_started: bool = BodyManager.trigger_stress_burst(false)
	_check(burst_started and BodyManager.panic <= 35.0, "stress_burst_relieves_panic", "%.2f" % BodyManager.panic)
	BodyManager.stress_burst_remaining = 0.0

	_enemy_far()
	BodyManager.fatigue = 0.0
	BodyManager.stress_load = 0.0
	BodyManager.panic = 60.0
	await _seconds(1.0)
	_check(BodyManager.panic < 59.0, "panic_recovers_in_safe_environment", "%.2f" % BodyManager.panic)
	_enemy_near()
	BodyManager.panic = 40.0
	await _seconds(0.5)
	_check(BodyManager.panic >= 40.0, "panic_does_not_recover_with_nearby_enemy", "%.2f" % BodyManager.panic)
	BodyManager.panic = 80.0
	await _frames(2)
	_check(BodyManager.should_panic_interrupt_reload(), "panic_threshold_and_near_enemy_can_interrupt")
	BodyManager.set_skill("discipline", 8.0)
	_check(not BodyManager.should_panic_interrupt_reload(), "discipline_8_immune_to_panic_interrupt")
	BodyManager.panic = 0.0
	await _seconds(0.6)
	var panic_gain_8: float = BodyManager.panic
	BodyManager.set_skill("discipline", 1.0)
	BodyManager.panic = 0.0
	await _seconds(0.6)
	var panic_gain_1: float = BodyManager.panic
	_check(panic_gain_1 > panic_gain_8 + 0.02, "discipline_slows_panic_gain",
		"%.2f vs %.2f" % [panic_gain_1, panic_gain_8])
	BodyManager.set_skill("discipline", 1.0)
	BodyManager.panic = 80.0
	await _seconds(0.2)
	await _shot("10_panic_and_enemy_marker")

	# 强制中断装填：不退还 D05，进度保留；R 在危险解除后继续且不重复扣弹。
	_enemy_far()
	BodyManager.fatigue = 0.0
	BodyManager.stress_load = 0.0
	BodyManager.panic = 0.0
	BodyManager.stress_burst_remaining = 0.0
	BodyManager.set_skill("discipline", 1.0)
	_player.call("_reset_reload_state")
	InventoryManager.set_weapon_loaded("weapon_main", false)
	await _frames(4)
	var d05_interrupt: int = InventoryManager.get_item_count("D05")
	await _send_key(KEY_R)
	await _frames(4)
	_check(bool(_player.call("is_reloading")), "panic_test_reload_starts_safe")
	await _seconds(0.25)
	var progress_before_interrupt: float = float(_player.call("get_reload_progress"))
	_enemy_near()
	BodyManager.panic = 80.0
	await _seconds(0.3)
	_check(not bool(_player.call("is_reloading")) and bool(_player.call("is_reload_interrupted")), "panic_interrupts_reload")
	_check(InventoryManager.get_item_count("D05") == d05_interrupt - 1, "interrupted_reload_does_not_refund_ammo")
	_check(float(_player.call("get_reload_progress")) >= progress_before_interrupt - 0.02, "interrupted_reload_keeps_progress",
		"%.3f -> %.3f" % [progress_before_interrupt, float(_player.call("get_reload_progress"))])
	_check(_reload_box.visible and _reload_label.text.contains("中断"), "interrupted_reload_bar_stays_visible", _reload_label.text)
	await _send_key(KEY_R)
	await _frames(4)
	_check(bool(_player.call("is_reload_interrupted")) and not bool(_player.call("is_reloading")) \
		and InventoryManager.get_item_count("D05") == d05_interrupt - 1, "r_blocked_while_panic_condition_persists")
	_enemy_far()
	BodyManager.panic = 30.0
	await _frames(4)
	await _send_key(KEY_R)
	await _frames(4)
	_check(bool(_player.call("is_reloading")) and not bool(_player.call("is_reload_interrupted")) \
		and InventoryManager.get_item_count("D05") == d05_interrupt - 1, "reload_resumes_without_extra_ammo")
	_check(float(_player.call("get_reload_progress")) >= progress_before_interrupt - 0.02, "resumed_reload_keeps_progress")
	_player.set("_reload_progress", 0.97)
	await _seconds(0.45)
	_check(InventoryManager.get_weapon_loaded("weapon_main"), "resumed_reload_finishes")

	# ---- 夜间视野：角色暴露、夜间瞄准距离、视锥角度、外部光源 ----
	Input.action_release("aim")
	_enemy_far()
	BodyManager.fatigue = 0.0
	BodyManager.stress_load = 0.0
	BodyManager.panic = 0.0
	BodyManager.stress_burst_remaining = 0.0
	_player.global_position = Vector2(900.0, 1200.0)
	_player.velocity = Vector2.ZERO
	_player.set("has_light", false)
	TimeManager.elapsed_seconds = 22.0 * 3600.0
	TimeManager.time_changed.emit()
	await _seconds(0.8)
	var vision_filter: Polygon2D = _world.get_node("VisionFilter")
	_check(_player.z_index > vision_filter.z_index, "player_exposed_above_vision_filter",
		"%d > %d" % [_player.z_index, vision_filter.z_index])
	var night_base_radius: float = float(_player.call("get_current_clear_radius"))
	await _shot("11_night_player_exposed")
	Input.action_press("aim")
	await _frames(3)
	await _aim_at(_targets[10], 0.8)
	var night_aim_radius: float = float(_player.call("get_current_clear_radius"))
	var night_aim_half_fov: float = float(_player.call("get_current_half_fov"))
	_check(absf(night_aim_radius - night_base_radius) < 1.0, "night_aim_distance_equals_non_aim",
		"%.1f vs %.1f" % [night_base_radius, night_aim_radius])
	_check(night_aim_half_fov < 7.5, "aim_fov_is_very_narrow", "%.2f" % night_aim_half_fov)
	await _shot("12_night_aim_narrow")
	var test_light := PointLight2D.new()
	test_light.texture = _player.call("_make_radial_light_texture")
	test_light.texture_scale = 2.6
	test_light.energy = 1.2
	test_light.color = Color(1.0, 0.76, 0.46, 1.0)
	test_light.position = Vector2(900.0 + 12.0 * GameConstants.PIXELS_PER_VISUAL_METER, 1200.0)
	_world.add_child(test_light)
	await _frames(8)
	var light_count: int = 0
	if vision_filter.material is ShaderMaterial:
		light_count = int((vision_filter.material as ShaderMaterial).get_shader_parameter("light_count"))
	_check(light_count >= 1, "night_world_light_collected", str(light_count))
	await _shot("13_night_light_in_cone")
	test_light.queue_free()
	Input.action_release("aim")
	_player.set("has_light", true)
	TimeManager.elapsed_seconds = 12.0 * 3600.0
	TimeManager.time_changed.emit()
	await _seconds(0.5)

	# ---- 防御/格挡/弹反：护甲减伤、正面格挡、短暂弹反窗口、恐慌削弱格挡 ----
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	_player.global_position = Vector2(900.0, 1200.0)
	_player.velocity = Vector2.ZERO
	InventoryManager.add_item("C07", 1, {}, false)
	var block_c07_idx: int = InventoryManager.find_first_slot("C07")
	InventoryManager.hold_melee_from_container("backpack", block_c07_idx)
	await _frames(6)
	await _aim_at(_targets[10], 0.4)
	var melee_source: Vector2 = _player.global_position + Vector2(60.0, 0.0)
	var armor_hp_before: float = BodyManager.hp
	var armor_result: Dictionary = _player.call("receive_melee_attack", 20.0, "blade", melee_source)
	var armor_loss: float = armor_hp_before - BodyManager.hp
	_check(not bool(armor_result.get("blocked", true)) and absf(armor_loss - 19.2) < 0.25,
		"armor_defense_reduces_incoming_damage", "%.2f" % armor_loss)
	BodyManager.reset_to_initial()
	Input.action_press("aim")
	await _frames(4)
	await _seconds(0.4)
	_check(bool(_player.call("is_guarding")), "melee_right_click_enters_guard")
	await _shot("14_guard_stance")
	var block_hp_before: float = BodyManager.hp
	var block_result: Dictionary = _player.call("receive_melee_attack", 20.0, "blade", melee_source)
	var block_loss: float = block_hp_before - BodyManager.hp
	_check(bool(block_result.get("blocked", false)) and not bool(block_result.get("parried", false)) \
		and absf(block_loss - 9.6) < 0.25, "front_guard_blocks_half_then_armor", "%.2f" % block_loss)
	Input.action_release("aim")
	await _frames(3)
	BodyManager.reset_to_initial()
	Input.action_press("aim")
	for i in range(30):
		if bool(_player.call("is_guarding")):
			break
		await _frames(1)
	var parry_hp_before: float = BodyManager.hp
	var parry_result: Dictionary = _player.call("receive_melee_attack", 20.0, "blade", melee_source)
	_check(bool(parry_result.get("parried", false)) and is_equal_approx(BodyManager.hp, parry_hp_before),
		"guard_parry_window_negates_attack")
	await _seconds(0.4)
	BodyManager.hp = 100.0
	BodyManager.panic = 100.0
	var panic_block_hp_before: float = BodyManager.hp
	var panic_block_result: Dictionary = _player.call("receive_melee_attack", 20.0, "blade", melee_source)
	var panic_block_loss: float = panic_block_hp_before - BodyManager.hp
	_check(bool(panic_block_result.get("blocked", false)) and absf(panic_block_loss - 14.4) < 0.25,
		"panic_reduces_guard_effectiveness", "%.2f" % panic_block_loss)
	Input.action_release("aim")
	await _frames(4)
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()

	# ---- 主菜单入口 ----
	var menu_scene: Node = load("res://modules/main_menu/main_menu.tscn").instantiate()
	add_child(menu_scene)
	await _frames(6)
	_check(menu_scene.get_node_or_null("MenuButtons/button_range") != null, "main_menu_has_target_range_button")
	menu_scene.queue_free()
	await _frames(4)

	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	print("COMBAT_CHECK_RESULT pass=%d fail=%d" % [_passes, _failures.size()])
	for f in _failures:
		print("COMBAT_CHECK_FAIL ", f)
	await _frames(2)
	get_tree().quit(0 if _failures.is_empty() else 1)

func _enemy_far() -> void:
	if _enemy_marker != null:
		_enemy_marker.global_position = Vector2(60000.0, 60000.0)

func _enemy_near() -> void:
	if _enemy_marker != null:
		_enemy_marker.global_position = _enemy_home

func _frames(count: int) -> void:
	for i in range(count):
		await get_tree().process_frame

func _seconds(seconds: float) -> void:
	await get_tree().create_timer(seconds).timeout

func _screen_of(node: Node2D) -> Vector2:
	return node.get_global_transform_with_canvas().origin

func _aim_at(node: Node2D, settle_seconds: float = 0.3) -> void:
	var pos: Vector2 = _screen_of(node)
	get_viewport().warp_mouse(pos)
	_send_mouse_motion(pos, Vector2.ZERO)
	await _frames(3)
	if settle_seconds > 0.0:
		await _seconds(settle_seconds)

func _send_click_on(node: Node2D) -> void:
	var pos: Vector2 = _screen_of(node)
	get_viewport().warp_mouse(pos)
	_send_mouse_motion(pos, Vector2.ZERO)
	await _frames(2)
	_send_mouse_button(pos, true)
	_send_mouse_button(pos, false)
	await _frames(2)

func _send_mouse_button(pos: Vector2, pressed: bool) -> void:
	var ev := InputEventMouseButton.new()
	ev.button_index = MOUSE_BUTTON_LEFT
	ev.pressed = pressed
	ev.position = pos
	ev.global_position = pos
	ev.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
	get_viewport().push_input(ev, true)

func _send_mouse_motion(pos: Vector2, relative: Vector2) -> void:
	var ev := InputEventMouseMotion.new()
	ev.position = pos
	ev.global_position = pos
	ev.relative = relative
	ev.button_mask = MOUSE_BUTTON_MASK_LEFT
	get_viewport().push_input(ev, true)

func _send_key(keycode: int) -> void:
	var down := InputEventKey.new()
	down.keycode = keycode
	down.physical_keycode = keycode
	down.pressed = true
	get_viewport().push_input(down)
	await _frames(1)
	var up := InputEventKey.new()
	up.keycode = keycode
	up.physical_keycode = keycode
	up.pressed = false
	get_viewport().push_input(up)
	await _frames(1)

func _shot(file_name: String) -> void:
	if DisplayServer.get_name() == "headless":
		print("COMBAT_CHECK_SHOT_SKIPPED headless ", file_name)
		return
	await RenderingServer.frame_post_draw
	var image: Image = get_viewport().get_texture().get_image()
	if image == null:
		push_error("COMBAT_CHECK_NO_IMAGE " + file_name)
		return
	image.save_png(OUT_DIR + file_name + ".png")
	print("COMBAT_CHECK_SHOT ", file_name)

func _check(condition: bool, name: String, detail: String = "") -> void:
	if condition:
		_passes += 1
		print("COMBAT_CHECK PASS ", name, (" " + detail) if detail != "" else "")
	else:
		_failures.append(name)
		print("COMBAT_CHECK FAIL ", name, (" " + detail) if detail != "" else "")
