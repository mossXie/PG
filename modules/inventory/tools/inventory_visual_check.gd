extends Node

## 物品库 / 方格背包 / 快捷栏拖拽 / HUD 调整 自动验收（开发期工具）。
## 用法：临时把 project.godot 的 run/main_scene 指向本场景，非 headless 运行；
## 跑完把 main_scene 改回 res://modules/main_menu/main_menu.tscn。

const WORLD_SCENE := "res://modules/world/world.tscn"
const OUT_DIR := "C:/Users/Administrator/Desktop/神罚瘟疫/visual_check/inventory/"

var _world: Node
var _hud: Node
var _player: Node2D
var _manager: Node
var _failures: Array = []
var _passes: int = 0

func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(OUT_DIR)
	get_tree().create_timer(180.0).timeout.connect(func() -> void:
		push_error("INV_CHECK_TIMEOUT")
		get_tree().quit(2))
	get_window().size = Vector2i(1280, 720)
	await _frames(3)

	_test_database()
	_test_inventory_logic()

	# 世界与 HUD
	_world = load(WORLD_SCENE).instantiate()
	add_child(_world)
	await _frames(24)
	_hud = _world.get_node("HUD")
	_player = _world.get_node("Player")
	_manager = get_tree().get_first_node_in_group("interaction_manager")
	_player.set_physics_process(false)
	_set_noon()
	_face_player(Vector2(154.0, 246.0))
	await _frames(10)
	_check(_manager != null, "interaction_manager_exists")
	_check(SettingsManager.get_bind_text("open_inventory") == "Tab", "inventory_default_key_tab")
	_check(SettingsManager.get_bind_text("interact") == "E", "interact_default_key_e")
	var quick_cells: Array = _hud.get("_quickbar_slots")
	_check(quick_cells.size() == 5, "hud_quickbar_cell_count", str(quick_cells.size()))
	if quick_cells.size() > 0:
		var cell_size: Vector2 = quick_cells[0].get("custom_minimum_size")
		_check(cell_size.x <= 46.0 and cell_size.y <= 46.0, "hud_quickbar_compact", str(cell_size))
	var bars: Dictionary = _hud.get("_bars")
	_check(float(bars["hp"].get("bar_height")) <= 5.0, "hud_stat_bar_thin", str(bars["hp"].get("bar_height")))
	var stance_panel: PanelContainer = _hud.get("_stance_panel")
	_check(stance_panel != null and stance_panel.anchor_left == 0.0 and stance_panel.anchor_top == 0.0 \
		and stance_panel.offset_top > 66.0 and stance_panel.offset_top < 120.0,
		"hud_stance_moved_under_clock", str(stance_panel.position) if stance_panel != null else "null")
	var icons: Dictionary = _hud.get("_buttons")
	if icons.has("inventory"):
		var icon_size: Vector2 = icons["inventory"].get("custom_minimum_size")
		_check(icon_size.x <= 30.0, "hud_icon_button_compact", str(icon_size))
	await _shot("00_world_hud_quickbar")
	await _shot("00b_world_start_closeup")

	# 拾取提示与实际拾取
	var pickup: Node = _find_pickup("F01")
	_check(pickup != null, "camp_pickup_spawned")
	if pickup != null:
		_player.global_position = pickup.global_position + Vector2(-42.0, 28.0)
		_face_player(pickup.global_position)
		await _seconds(0.35)
		var prompt: String = _manager.call("get_prompt_text") if _manager != null else ""
		print("INV_CHECK_PICKUP_PROMPT=", prompt)
		_check(prompt.contains("拾取") and prompt.contains("军用面包"), "pickup_prompt_visible")
		await _shot("01_interaction_prompt")
		var before: int = InventoryManager.get_item_count("F01")
		var ev := InputEventAction.new()
		ev.action = "interact"
		ev.pressed = true
		if _manager != null:
			_manager.call("_unhandled_input", ev)
		await _frames(3)
		var after: int = InventoryManager.get_item_count("F01")
		_check(after == before + 1, "pickup_adds_item", "%d -> %d" % [before, after])
		_check(not is_instance_valid(pickup), "pickup_removed_after_taken")

	# 水井长按打水（进度条每帧线性更新由 HUD 负责；这里检查交互与数值）
	if _manager != null:
		var qidx: int = InventoryManager.find_first_quickbar_slot("U46")
		if qidx >= 0:
			InventoryManager.quickbar[qidx]["portions"] = 1
			InventoryManager.inventory_changed.emit()
		_player.global_position = Vector2(360.0, 1078.0)
		_face_player(Vector2(360.0, 1006.0))
		await _seconds(0.3)
		var well_prompt: String = _manager.call("get_prompt_text")
		print("INV_CHECK_WELL_PROMPT=", well_prompt)
		_check(well_prompt.contains("打满水壶"), "well_prompt_hold")
		await _shot("01b_well_water_prompt")
		Input.action_press("interact")
		await _seconds(0.25)
		var partial_progress: float = float(_manager.call("get_hold_progress"))
		var hud_bar: ProgressBar = _hud.get("_prompt_bar")
		var hud_progress_a: float = float(hud_bar.value)
		var hud_bar_visible: bool = bool(hud_bar.visible)
		await _shot("01c_well_water_progress")
		await _seconds(0.25)
		var hud_progress_b: float = float(hud_bar.value)
		await _seconds(0.85)
		Input.action_release("interact")
		await _frames(3)
		print("INV_CHECK_WELL_PROGRESS=", partial_progress, " HUD=", hud_progress_a, " -> ", hud_progress_b)
		_check(partial_progress > 0.05 and partial_progress < 0.9, "well_hold_progress_continuous", str(partial_progress))
		_check(hud_bar_visible and hud_progress_b > hud_progress_a + 0.1, "hud_hold_progress_linear",
			"%s -> %s visible=%s" % [hud_progress_a, hud_progress_b, hud_bar_visible])
		_check(InventoryManager.get_water_flask_portions() == 3, "well_refill_to_full",
			str(InventoryManager.get_water_flask_portions()))

	# 背包浮窗：方格 / 详情 / 拖拽（先把快捷栏的 F01 拖到背包空格 4）
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	BodyManager.satiety = 40.0
	_set_noon()
	var moved_food: bool = InventoryManager.move_between_containers(
		"quickbar", InventoryManager.find_first_quickbar_slot("F01"), "backpack", 4)
	_check(moved_food, "move_quickbar_to_backpack")
	_check(InventoryManager.get_quickbar_cell(0).is_empty(), "quickbar_emptied_after_move")
	_hud.call("open_panel", "inventory")
	await _frames(6)
	_check(get_tree().paused, "inventory_panel_pauses_tree")
	_check(_hud.call("has_open_panel"), "inventory_panel_open")
	_check(bool(_hud.get("_root").visible), "hud_quickbar_visible_with_inventory")
	var panel: Control = _hud.get("_panels")["inventory"]
	var window: PanelContainer = panel.get("_window")
	var viewport_size: Vector2 = get_viewport().get_visible_rect().size
	var equipment_cells: Dictionary = panel.get("_equipment_cells")
	_check(equipment_cells.size() == 14, "panel_has_14_equipment_slots", str(equipment_cells.size()))
	_check(panel.get("_dummy") != null, "panel_has_equipment_dummy")
	_check(String(InventoryManager.get_equipment_slot("body").get("id", "")) == "U09", "panel_starter_body_equipped")
	var defense_label: Label = panel.get("_defense_label")
	_check(defense_label != null and defense_label.text.contains("防御 1"), "equipment_panel_defense_label",
		defense_label.text if defense_label != null else "null")
	var drag_preview_top = get_tree().get_first_node_in_group("drag_preview_layer")
	_check(drag_preview_top != null and int(drag_preview_top.get("layer")) == 90, "drag_preview_top_layer")
	_check(window != null and window.size.x < viewport_size.x * 0.75 and window.size.y < viewport_size.y * 0.75,
		"inventory_window_not_fullscreen", str(window.size) if window != null else "null")
	# 模拟按住标题栏拖动窗口
	if window != null:
		var start_pos: Vector2 = window.position
		var press := InputEventMouseButton.new()
		press.button_index = MOUSE_BUTTON_LEFT
		press.pressed = true
		press.global_position = window.position + Vector2(40.0, 12.0)
		panel.call("_on_header_gui_input", press)
		var motion := InputEventMouseMotion.new()
		motion.global_position = press.global_position + Vector2(90.0, 45.0)
		panel.call("_on_header_gui_input", motion)
		var release := InputEventMouseButton.new()
		release.button_index = MOUSE_BUTTON_LEFT
		release.pressed = false
		release.global_position = motion.global_position
		panel.call("_on_header_gui_input", release)
		_check(window.position.distance_to(start_pos) > 10.0, "inventory_window_draggable",
			"%s -> %s" % [start_pos, window.position])
		window.position = start_pos
	await _frames(3)
	await _shot("02_inventory_panel")
	# 右键刺刀：菜单 → 装到主武器上
	var c01_cell = panel.get("_cells")[0]
	_check(String(InventoryManager.get_slot(0).get("id", "")) == "C01", "starter_bayonet_in_backpack")
	var right_click := InputEventMouseButton.new()
	right_click.button_index = MOUSE_BUTTON_RIGHT
	right_click.pressed = true
	right_click.global_position = Vector2(560.0, 300.0)
	c01_cell.call("_gui_input", right_click)
	await _frames(3)
	var context_layer: Control = panel.get("_context_layer")
	_check(context_layer != null and context_layer.visible, "bayonet_right_click_menu_opens")
	var menu_labels := PackedStringArray()
	var attach_button: Button = null
	if context_layer != null:
		for button in panel.get("_context_buttons").get_children():
			if button is Button:
				menu_labels.append(button.text)
				if button.text == "装到主武器上":
					attach_button = button
	_check(menu_labels.has("手持（近战）") and menu_labels.has("装到主武器上"), "bayonet_menu_actions", ",".join(menu_labels))
	await _shot("02c_bayonet_context_menu")
	if attach_button != null:
		attach_button.emit_signal("pressed")
	await _frames(5)
	_check(InventoryManager.is_bayonet_attached() \
		and InventoryManager.get_equipment_slot("weapon_secondary").is_empty() \
		and InventoryManager.get_attached_bayonet_item_id() == "C01" \
		and InventoryManager.get_item_count("C01") == 1,
		"bayonet_menu_attaches_to_main_weapon_and_frees_secondary")
	await _shot("02d_bayonet_attached_secondary_free")
	InventoryManager.detach_bayonet()
	InventoryManager.return_bayonet_to_backpack()
	await _frames(4)
	# 真实输入事件：快捷栏 → 背包拖拽，检查拖拽预览不会藏在背包面板后面
	var drag_source: Control = _hud.get("_quickbar_slots")[1]
	var drag_target: Control = panel.get("_cells")[3]
	var drag_from: Vector2 = drag_source.get_global_rect().get_center()
	var drag_to: Vector2 = drag_target.get_global_rect().get_center()
	_send_mouse_button(drag_from, true)
	await _frames(1)
	for step in range(1, 9):
		_send_mouse_motion(drag_from.lerp(drag_to, float(step) / 8.0), (drag_to - drag_from) / 8.0)
		await _frames(1)
	await _frames(2)
	await _shot("02b_drag_quickbar_to_backpack")
	_check(drag_preview_top != null and drag_preview_top.get("_preview") != null, "drag_preview_visible_above_panel")
	_send_mouse_button(drag_to, false)
	await _frames(4)
	_check(String(InventoryManager.get_slot(3).get("id", "")) == "U46" \
		and InventoryManager.get_quickbar_cell(1).is_empty(), "real_drag_quickbar_to_backpack")
	_check(drag_preview_top != null and drag_preview_top.get("_preview") == null, "drag_preview_cleared_after_drop")
	InventoryManager.move_between_containers("backpack", 3, "quickbar", 1)
	await _frames(3)
	# 空格不可点击：当前选择名称不变，右侧不会出现“未选择物品”
	var selected_before_click: int = int(panel.get("_selected_index"))
	var empty_index: int = _first_empty_backpack_slot()
	panel.call("select_slot", empty_index)
	_check(int(panel.get("_selected_index")) == selected_before_click and empty_index >= 0,
		"empty_cell_click_keeps_selection", "%d -> %d" % [selected_before_click, int(panel.get("_selected_index"))])
	var detail_name_label: Label = panel.get("_detail_name")
	_check(detail_name_label.text != "未选择物品" and detail_name_label.text != "", "no_unselected_placeholder",
		detail_name_label.text)
	# 拖拽预览包含物品小图块
	var first_cell = panel.get("_cells")[0]
	var preview: Control = first_cell.call("_make_drag_preview", InventoryManager.get_slot(0))
	_check(preview != null and preview.get_child_count() > 0 and preview.get_child(0).get_child_count() >= 2,
		"drag_preview_contains_tile")
	if preview != null:
		preview.free()
	panel.call("select_slot", 0)
	await _frames(4)
	await _shot("03_inventory_panel_weapon")
	var f01_index: int = InventoryManager.find_first_slot("F01")
	panel.call("select_slot", f01_index)
	await _frames(4)
	await _shot("04_inventory_panel_food")
	# 面板内点击使用按钮
	var satiety_before: float = BodyManager.satiety
	var f01_before: int = InventoryManager.get_item_count("F01")
	panel.call("_on_use_pressed")
	await _frames(4)
	_check(BodyManager.satiety > satiety_before, "panel_use_food_satiety",
		"%.1f -> %.1f" % [satiety_before, BodyManager.satiety])
	_check(InventoryManager.get_item_count("F01") == f01_before - 1, "panel_use_food_consumes")
	await _shot("05_inventory_after_eat")
	# 拖放：从快捷栏拖回背包空格的逻辑（面板入口）
	var q_before: int = InventoryManager.get_quickbar_count()
	var target_empty: int = _first_empty_backpack_slot()
	var drag_data := { "source": "quickbar", "quickbar_index": 1, "slot_index": 1 }
	panel.call("handle_backpack_drop", target_empty, drag_data)
	await _frames(3)
	_check(InventoryManager.get_quickbar_cell(1).is_empty(), "quickbar_drop_to_backpack_clears_source")
	_check(InventoryManager.get_quickbar_count() == q_before - 1, "quickbar_drop_to_backpack_count",
		"%d -> %d" % [q_before, InventoryManager.get_quickbar_count()])
	# 丢弃：生成地面拾取物
	var drop_before: int = _count_pickups()
	var drop_slot: int = InventoryManager.find_first_slot("D05")
	var dropped_ok: bool = InventoryManager.drop_item(drop_slot, 1)
	await _frames(4)
	_check(dropped_ok, "drop_item_succeeds")
	_check(_count_pickups() == drop_before + 1, "drop_spawns_pickup",
		"%d -> %d" % [drop_before, _count_pickups()])
	_hud.call("close_panel")
	await _frames(4)
	_check(not get_tree().paused, "panel_close_unpauses")

	# 超重显示与面板
	InventoryManager.add_item("D11", 5, {}, false)
	await _frames(4)
	_check(InventoryManager.is_overweight(), "overweight_detected",
		"weight=%.2f capacity=%.2f" % [InventoryManager.get_total_weight(), InventoryManager.get_capacity()])
	_check(float(BodyManager.carry_ratio) > 1.0, "body_carry_ratio_synced",
		str(BodyManager.carry_ratio))
	await _frames(4)
	_check(bool(_hud.get("_load_label").visible) or InventoryManager.is_overweight(), "overweight_hud_label_or_state")
	await _shot("06_world_overweight")
	_hud.call("open_panel", "inventory")
	await _frames(6)
	await _shot("07_inventory_overweight_panel")
	_hud.call("close_panel")
	await _frames(4)

	# Esc 暂停菜单只保留系统级入口，不再塞入角色/背包/帮助
	InventoryManager.reset_to_initial()
	var pause_menu: Node = _world.get_node("PauseMenu")
	pause_menu.call("open_menu")
	await _frames(4)
	var menu_box: Node = pause_menu.get_node("CenterContainer/MenuBox")
	_check(not menu_box.has_node("CharacterButton") and not menu_box.has_node("InventoryButton") \
		and not menu_box.has_node("HelpButton"), "pause_menu_no_gameplay_entries")
	await _shot("08_pause_menu_clean")
	pause_menu.call("close_menu")
	await _frames(3)

	# 会话状态复位
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	TimeManager.reset_to_initial()
	print("INV_CHECK_RESULT pass=%d fail=%d" % [_passes, _failures.size()])
	for f in _failures:
		print("INV_CHECK_FAIL ", f)
	await _frames(2)
	get_tree().quit(0 if _failures.is_empty() else 1)

func _test_database() -> void:
	_check(ItemDB.is_loaded(), "itemdb_loaded")
	_check(ItemDB.get_count() == 327, "itemdb_count_327", str(ItemDB.get_count()))
	var prefix_expected := { "W": 35, "C": 35, "H": 32, "D": 35, "U": 60, "F": 30, "M": 25, "T": 75 }
	for prefix in prefix_expected.keys():
		var n := 0
		for id in ItemDB.get_ids():
			if String(id).begins_with(String(prefix)):
				n += 1
		_check(n == int(prefix_expected[prefix]), "itemdb_prefix_%s" % prefix, "%d != %d" % [n, int(prefix_expected[prefix])])
	var bad_name := 0
	var bad_weight := 0
	for id in ItemDB.get_ids():
		var data := ItemDB.get_item(String(id))
		if String(data.get("name", "")).strip_edges() == "":
			bad_name += 1
		if not (data.get("weight", null) is float or data.get("weight", null) is int):
			bad_weight += 1
	_check(bad_name == 0, "itemdb_names_nonempty", str(bad_name))
	_check(bad_weight == 0, "itemdb_weights_numeric", str(bad_weight))
	_check(ItemDB.get_item("W01").get("name", "") == "九年式步兵枪", "itemdb_w01_name")
	_check(ItemDB.get_item("F01").get("stack_limit", 0) == 10, "itemdb_f01_stack_limit")
	_check(ItemDB.get_item("U46").get("container_capacity", 0) == 3, "itemdb_flask_capacity")
	_check(ItemDB.get_item("F01").get("use_action", "") == "eat", "itemdb_f01_use_action")
	_check(ItemDB.get_item("M01").get("use_action", "") == "bandage", "itemdb_m01_use_action")
	_check(ItemDB.get_short_label("F01") == "包", "itemdb_short_label_f01", ItemDB.get_short_label("F01"))
	_check(ItemDB.get_short_label("W01") == "枪", "itemdb_short_label_w01", ItemDB.get_short_label("W01"))
	var missing_icon_keys := 0
	var missing_icon_textures := 0
	for id in ItemDB.get_ids():
		var icon_item := ItemDB.get_item(String(id))
		if String(icon_item.get("icon", "")) == "":
			missing_icon_keys += 1
		elif ItemDB.get_icon_texture(String(id)) == null:
			missing_icon_textures += 1
	_check(missing_icon_keys == 0, "itemdb_all_items_have_icon_key", str(missing_icon_keys))
	_check(missing_icon_textures == 0, "itemdb_all_icon_textures_loaded", str(missing_icon_textures))
	_check(ItemDB.get_icon_key("W01") == "firearm" and ItemDB.get_icon_key("F01") == "bread" \
		and ItemDB.get_icon_key("U39") == "coat", "same_type_items_share_icon")
	var w01_stats: Dictionary = ItemDB.get_item("W01").get("stats", {})
	_check(int(w01_stats.get("damage", 0)) == 85 and String(w01_stats.get("dispersion", "")) == "1.8°" \
		and String(w01_stats.get("single_reload_seconds", "")) == "8" \
		and is_equal_approx(float(w01_stats.get("handling", 0.0)), 3.0) \
		and bool(w01_stats.get("bayonet_compatible", false)), "w01_combat_data_present")

func _test_inventory_logic() -> void:
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	_check(InventoryManager.get_grid_size() == 40, "grid_size_40", str(InventoryManager.get_grid_size()))
	_check(InventoryManager.slots.size() == 40, "grid_array_40", str(InventoryManager.slots.size()))
	_check(InventoryManager.quickbar.size() == 5, "quickbar_array_5", str(InventoryManager.quickbar.size()))
	_check(InventoryManager.EQUIPMENT_SLOT_DEFS.size() == 14, "equipment_def_count_14",
		str(InventoryManager.EQUIPMENT_SLOT_DEFS.size()))
	_check(InventoryManager.get_slot_count() == 2, "starter_backpack_slots", str(InventoryManager.get_slot_count()))
	_check(InventoryManager.get_quickbar_count() == 3, "starter_quickbar_slots", str(InventoryManager.get_quickbar_count()))
	_check(InventoryManager.get_equipment_count() == 2, "starter_equipment_slots", str(InventoryManager.get_equipment_count()))
	_check(String(InventoryManager.get_equipment_slot("body").get("id", "")) == "U09", "starter_body_u09")
	_check(String(InventoryManager.get_equipment_slot("weapon_main").get("id", "")) == "W01" \
		and InventoryManager.get_active_weapon_slot() == "weapon_main", "starter_weapon_main_w01")
	_check(InventoryManager.can_equip("weapon_main", "W01") and InventoryManager.can_equip("weapon_secondary", "C01") \
		and not InventoryManager.can_equip("weapon_main", "C01"), "weapon_slot_compatibility")
	_check(InventoryManager.can_equip("weapon_secondary", "C07") and InventoryManager.is_melee_item("C07") \
		and not InventoryManager.is_melee_item("W01"), "melee_weapon_slot_compatibility")
	_check(InventoryManager.get_melee_modes("C07") == ["slash", "thrust"] \
		and InventoryManager.get_melee_modes("C19") == ["slash"] \
		and InventoryManager.get_melee_modes("C34") == ["thrust"] \
		and InventoryManager.get_melee_modes("C35") == ["slash", "thrust"], "melee_attack_modes_from_damage_type")
	_check(InventoryManager.get_weapon_loaded("weapon_main"), "starter_weapon_loaded")
	var starter_bayonet_slot: int = InventoryManager.find_first_slot("C01")
	var held_bayonet_ok: bool = InventoryManager.hold_bayonet_from_container("backpack", starter_bayonet_slot)
	_check(held_bayonet_ok and InventoryManager.get_active_weapon_slot() == "weapon_secondary" \
		and not InventoryManager.is_bayonet_attached(), "hold_bayonet_from_container")
	var returned_bayonet_ok: bool = InventoryManager.return_bayonet_to_backpack()
	_check(returned_bayonet_ok and InventoryManager.get_active_weapon_slot() == "weapon_main" \
		and InventoryManager.find_first_slot("C01") >= 0, "bayonet_return_restores_main")
	_check(String(InventoryManager.get_quickbar_cell(0).get("id", "")) == "F01", "starter_quickbar_first_bread")
	_check(is_equal_approx(InventoryManager.get_total_weight(), 8.35), "starter_weight_8_35",
		"%.3f" % InventoryManager.get_total_weight())
	_check(is_equal_approx(InventoryManager.get_capacity(), 15.0), "capacity_15_default",
		"%.2f" % InventoryManager.get_capacity())
	_check(is_equal_approx(float(BodyManager.carry_ratio), InventoryManager.get_weight_ratio()),
		"carry_ratio_synced", "%.4f" % BodyManager.carry_ratio)

	# 堆叠上限
	var f01_before: int = InventoryManager.get_item_count("F01")
	InventoryManager.add_item("F01", 12, {}, false)
	_check(InventoryManager.get_item_count("F01") == f01_before + 12, "stack_add_total")
	var f01_slots := 0
	for container in [InventoryManager.slots, InventoryManager.quickbar]:
		for slot in container:
			if slot is Dictionary and String(slot.get("id", "")) == "F01":
				if container == InventoryManager.slots:
					f01_slots += 1
				_check(int(slot.get("count", 0)) <= 10, "stack_limit_respected")
	_check(f01_slots == 2, "stack_overflows_new_slot", str(f01_slots))

	# 背包 40 格容量与满格行为
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	var added38: int = InventoryManager.add_item("W02", 38, {}, false)
	_check(added38 == 38 and InventoryManager.get_slot_count() == 40, "backpack_grid_full_by_40",
		"added=%d occupied=%d" % [added38, InventoryManager.get_slot_count()])
	var added_over: int = InventoryManager.add_item("W03", 1, {}, false)
	_check(added_over == 0 and InventoryManager.get_slot_count() == 40, "backpack_full_rejects")

	# 容器间移动/交换
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	var weight_before: float = InventoryManager.get_total_weight()
	var first_q: int = InventoryManager.find_first_quickbar_slot("F01")
	_check(InventoryManager.move_between_containers("quickbar", first_q, "backpack", 4),
		"move_quickbar_to_backpack_ok")
	_check(InventoryManager.get_quickbar_cell(first_q).is_empty(), "move_clears_quickbar_source")
	_check(String(InventoryManager.get_slot(4).get("id", "")) == "F01", "move_places_backpack_target")
	_check(is_equal_approx(InventoryManager.get_total_weight(), weight_before), "move_keeps_weight")
	_check(InventoryManager.move_between_containers("backpack", 4, "quickbar", first_q),
		"move_backpack_to_quickbar_ok")
	_check(InventoryManager.get_slot(4).is_empty() and String(InventoryManager.get_quickbar_cell(first_q).get("id", "")) == "F01",
		"move_back_restores")
	# 交换（快捷栏 F01 与背包 C01）
	_check(InventoryManager.move_between_containers("quickbar", 0, "backpack", 0),
		"swap_quickbar_backpack_ok")
	_check(String(InventoryManager.get_slot(0).get("id", "")) == "F01" \
		and String(InventoryManager.get_quickbar_cell(0).get("id", "")) == "C01", "swap_exchanges_items")
	_check(is_equal_approx(InventoryManager.get_total_weight(), weight_before), "swap_keeps_weight")
	_check(InventoryManager.move_between_containers("backpack", 0, "quickbar", 0), "swap_back_ok")
	# 合并：快捷栏 1 个 F01 叠到背包 9 个 F01 上，合并为 10
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	InventoryManager.add_item("F01", 9, {}, false)
	var q_merge: int = InventoryManager.find_first_quickbar_slot("F01")
	var b_merge: int = InventoryManager.find_first_slot("F01")
	_check(InventoryManager.move_between_containers("quickbar", q_merge, "backpack", b_merge), "merge_move_ok")
	_check(InventoryManager.get_quickbar_cell(q_merge).is_empty() \
		and int(InventoryManager.get_slot(b_merge).get("count", 0)) == 10, "merge_to_stack_limit_10")

	# 装备栏：穿戴、卸下、交换与兼容性
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	_check(InventoryManager.get_equipment_defense() == 1, "equipment_defense_starter",
		str(InventoryManager.get_equipment_defense()))
	_check(InventoryManager.can_equip("head", "U01") and not InventoryManager.can_equip("head", "W01"),
		"equipment_slot_compatibility")
	var accepted_slots := {}
	var missing_u_slots := PackedStringArray()
	for def in InventoryManager.EQUIPMENT_SLOT_DEFS:
		if not def.has("accept"):
			continue
		var accept_value = def["accept"]
		if accept_value is Array:
			for accepted_type in accept_value:
				accepted_slots[String(accepted_type)] = true
		else:
			accepted_slots[String(accept_value)] = true
	for id in ItemDB.get_ids():
		if String(id).begins_with("U"):
			var u_slot: String = String(ItemDB.get_item(String(id)).get("stats", {}).get("slot", ""))
			if u_slot == "" or not accepted_slots.has(u_slot):
				missing_u_slots.append(String(id))
	_check(missing_u_slots.size() == 2 and missing_u_slots.has("U56") and missing_u_slots.has("U57"),
		"only_mount_saddle_items_outside_personal_slots", ",".join(missing_u_slots))
	_check(InventoryManager.unequip_to_container("body", "backpack", 3), "unequip_body_to_backpack")
	_check(InventoryManager.get_equipment_slot("body").is_empty() \
		and String(InventoryManager.get_slot(3).get("id", "")) == "U09", "unequip_moves_item")
	_check(InventoryManager.equip_from_container("backpack", 3, "body"), "equip_body_from_backpack")
	_check(String(InventoryManager.get_equipment_slot("body").get("id", "")) == "U09", "equip_restores_body")
	InventoryManager.add_item("U01", 1, {}, false)
	var u01_idx: int = InventoryManager.find_first_slot("U01")
	_check(InventoryManager.equip_from_container("backpack", u01_idx, "head"), "equip_head_u01")
	_check(String(InventoryManager.get_equipment_slot("head").get("id", "")) == "U01", "head_slot_filled")
	_check(InventoryManager.get_equipment_defense() == 2, "equipment_defense_sums_slots",
		str(InventoryManager.get_equipment_defense()))
	InventoryManager.add_item("U10", 1, {}, false)
	var u10_idx: int = InventoryManager.find_first_slot("U10")
	_check(InventoryManager.equip_from_container("backpack", u10_idx, "body"), "equip_swap_body")
	_check(String(InventoryManager.get_equipment_slot("body").get("id", "")) == "U10" \
		and String(InventoryManager.get_slot(u10_idx).get("id", "")) == "U09", "equip_swap_returns_old_item")
	InventoryManager.reset_to_initial()
	var q_flask_slot: int = InventoryManager.find_first_quickbar_slot("U46")
	_check(InventoryManager.equip_from_container("quickbar", q_flask_slot, "gear_1"), "equip_flask_to_waist")
	_check(InventoryManager.get_water_flask_portions() == 3, "water_flask_portions_from_equipment")

	# 进食（快捷栏）
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	BodyManager.satiety = 40.0
	var before_sat: float = BodyManager.satiety
	var msg: String = InventoryManager.use_quickbar(0)
	print("INV_CHECK_EAT_MSG=", msg)
	_check(is_equal_approx(BodyManager.satiety, before_sat + 30.0), "eat_satiety_plus_30", str(BodyManager.satiety))
	_check(InventoryManager.get_item_count("F01") == 0, "eat_consumes_one")
	_check(InventoryManager.get_quickbar_cell(0).is_empty(), "eat_clears_quickbar_cell")

	# 饮水（水壶）
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	BodyManager.hydration = 50.0
	var qflask: int = InventoryManager.find_first_quickbar_slot("U46")
	msg = InventoryManager.use_quickbar(qflask)
	print("INV_CHECK_FLASK_MSG=", msg)
	_check(is_equal_approx(BodyManager.hydration, 85.0), "flask_hydration_plus_35", str(BodyManager.hydration))
	_check(InventoryManager.get_water_flask_portions() == 2, "flask_portions_decrement",
		str(InventoryManager.get_water_flask_portions()))

	# 包扎
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	BodyManager.bleeding = 40.0
	var qbandage: int = InventoryManager.find_first_quickbar_slot("M01")
	msg = InventoryManager.use_quickbar(qbandage)
	print("INV_CHECK_BANDAGE_MSG=", msg)
	_check(is_equal_approx(BodyManager.bleeding, 10.0), "bandage_bleeding_minus_30", str(BodyManager.bleeding))

	# 无伤口不消耗
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	qbandage = InventoryManager.find_first_quickbar_slot("M01")
	msg = InventoryManager.use_quickbar(qbandage)
	_check(msg.contains("没有需要包扎"), "bandage_requires_bleeding", msg)
	_check(InventoryManager.get_item_count("M01") == 1, "bandage_not_consumed_without_bleed")

	# 夹板
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	BodyManager.injuries["leg"] = 5.0
	InventoryManager.add_item("M25", 1, {}, false)
	var idx: int = InventoryManager.find_first_slot("M25")
	msg = InventoryManager.use_slot(idx)
	print("INV_CHECK_SPLINT_MSG=", msg)
	_check(is_equal_approx(float(BodyManager.injuries["leg"]), 0.0), "splint_heals_leg_injury")

	# 快捷栏点击使用
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	_check(InventoryManager.get_quickbar_count() == 3, "quickbar_has_three_starter_items")
	_check(String(InventoryManager.get_quickbar_cell(0).get("id", "")) == "F01", "quickbar_cell_access")
	BodyManager.satiety = 40.0
	InventoryManager.use_quickbar(0)
	_check(InventoryManager.get_item_count("F01") == 0, "quickbar_use_consumes")

	# 存读档数据
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	var saved := InventoryManager.to_dict()
	InventoryManager.add_item("T55", 10, {}, false)
	InventoryManager.from_dict(saved)
	_check(InventoryManager.get_item_count("T55") == 0, "inventory_roundtrip_restores")
	_check(InventoryManager.slots.size() == 40 and InventoryManager.quickbar.size() == 5 \
		and InventoryManager.equipment.size() == 14, "roundtrip_keeps_fixed_grid")
	var cfg := ConfigFile.new()
	SaveManager.call("_write_game_data", cfg)
	_check(cfg.has_section("data_inventory"), "save_writes_inventory_section")
	_check(cfg.has_section_key("data_inventory", "slots") and cfg.has_section_key("data_inventory", "quickbar") \
		and cfg.has_section_key("data_inventory", "equipment"), "save_writes_grid_quickbar_equipment")
	var tmp_path := "user://inventory_test_tmp.cfg"
	var save_err: int = cfg.save(tmp_path)
	var cfg_loaded := ConfigFile.new()
	var load_err: int = cfg_loaded.load(tmp_path)
	var loaded_slots: Array = cfg_loaded.get_value("data_inventory", "slots", [])
	var loaded_quick: Array = cfg_loaded.get_value("data_inventory", "quickbar", [])
	var loaded_equipment: Dictionary = cfg_loaded.get_value("data_inventory", "equipment", {})
	_check(save_err == OK and load_err == OK and loaded_slots.size() == 40 and loaded_quick.size() == 5 \
		and loaded_equipment.size() == 14,
		"save_file_inventory_roundtrip", "err=%d/%d slots=%d quick=%d equip=%d" % [save_err, load_err, loaded_slots.size(), loaded_quick.size(), loaded_equipment.size()])
	if loaded_slots.size() > 0:
		var first_slot: Dictionary = loaded_slots[0]
		_check(String(first_slot.get("id", "")) == String(InventoryManager.slots[0].get("id", "")),
			"save_file_slot_identity")
	DirAccess.remove_absolute(ProjectSettings.globalize_path(tmp_path))
	# 旧存档只有紧凑 slots、没有 quickbar 时也能加载
	var legacy := { "slots": [ { "id": "W01", "count": 1 } ], "active_effects": [] }
	InventoryManager.from_dict(legacy)
	_check(String(InventoryManager.get_equipment_slot("weapon_main").get("id", "")) == "W01" \
		and InventoryManager.get_slot_count() == 0 and InventoryManager.get_quickbar_count() == 0 \
		and InventoryManager.get_equipment_count() == 1 \
		and InventoryManager.slots.size() == 40 and InventoryManager.equipment.size() == 14,
		"legacy_compact_save_loads_and_migrates_w01")
	var old_equipment_save := {
		"slots": [],
		"quickbar": [],
		"equipment": {
			"body": { "id": "U09", "count": 1 },
			"gear_waist_1": { "id": "U46", "count": 1, "portions": 3 },
			"gear_saddle": { "id": "U56", "count": 1 },
		},
		"active_effects": [],
	}
	InventoryManager.from_dict(old_equipment_save)
	_check(InventoryManager.find_equipment_slot_with_item("U46") != "" \
		and int(InventoryManager.get_equipment_slot(InventoryManager.find_equipment_slot_with_item("U46")).get("portions", 0)) == 3,
		"legacy_detailed_gear_migrates_to_grouped_slot")
	_check(InventoryManager.find_first_slot("U56") >= 0, "legacy_mount_equipment_falls_back_to_backpack")
	InventoryManager.reset_to_initial()
	InventoryManager.set_weapon_loaded("weapon_main", false)
	InventoryManager.add_item("C07", 1, {}, false)
	var state_c07_idx: int = InventoryManager.find_first_slot("C07")
	InventoryManager.hold_melee_from_container("backpack", state_c07_idx)
	var packed_bayonet: int = InventoryManager.find_first_slot("C01")
	var weapon_state_saved: bool = InventoryManager.attach_bayonet_from_container("backpack", packed_bayonet)
	var attached_count_before: int = InventoryManager.get_item_count("C01")
	var attached_weight_before: float = InventoryManager.get_total_weight()
	var weapon_saved: Dictionary = InventoryManager.to_dict()
	InventoryManager.reset_to_initial()
	InventoryManager.from_dict(weapon_saved)
	_check(weapon_state_saved and InventoryManager.is_bayonet_attached() \
		and String(InventoryManager.get_equipment_slot("weapon_secondary").get("id", "")) == "C07" \
		and InventoryManager.get_attached_bayonet_item_id() == "C01" \
		and InventoryManager.get_item_count("C01") == attached_count_before \
		and is_equal_approx(InventoryManager.get_total_weight(), attached_weight_before) \
		and not InventoryManager.get_weapon_loaded("weapon_main"), "weapon_state_roundtrip")
	_check(InventoryManager.cycle_active_weapon() \
		and InventoryManager.get_active_weapon_slot() == "weapon_secondary" \
		and InventoryManager.is_bayonet_attached(), "attached_bayonet_does_not_block_secondary_slot")
	_check(InventoryManager.detach_bayonet() \
		and InventoryManager.find_first_slot("C01") >= 0 \
		and String(InventoryManager.get_equipment_slot("weapon_secondary").get("id", "")) == "C07",
		"detach_bayonet_moves_to_backpack_when_secondary_occupied")
	# 旧存档格式：刺刀在副武器槽且 bayonet_attached=true，读取时迁移为附挂存储并释放副武器槽。
	InventoryManager.reset_to_initial()
	var old_bayonet_save: Dictionary = InventoryManager.to_dict()
	var old_bayonet_slot: Dictionary = (old_bayonet_save["slots"][0] as Dictionary).duplicate(true)
	old_bayonet_save["slots"][0] = {}
	old_bayonet_save["equipment"]["weapon_secondary"] = old_bayonet_slot
	old_bayonet_save.erase("attached_bayonet")
	old_bayonet_save["bayonet_attached"] = true
	InventoryManager.reset_to_initial()
	InventoryManager.from_dict(old_bayonet_save)
	_check(InventoryManager.is_bayonet_attached() \
		and InventoryManager.get_equipment_slot("weapon_secondary").is_empty() \
		and InventoryManager.get_attached_bayonet_item_id() == "C01",
		"legacy_attached_bayonet_migrates_out_of_secondary")
	InventoryManager.reset_to_initial()
	InventoryManager.add_item("C07", 1, {}, false)
	var c07_idx: int = InventoryManager.find_first_slot("C07")
	_check(InventoryManager.hold_melee_from_container("backpack", c07_idx) \
		and InventoryManager.get_active_weapon_slot() == "weapon_secondary" \
		and String(InventoryManager.get_equipment_slot("weapon_secondary").get("id", "")) == "C07" \
		and not InventoryManager.is_bayonet_attached(), "hold_general_melee_weapon")
	_check(InventoryManager.return_secondary_to_backpack() \
		and InventoryManager.find_first_slot("C07") >= 0, "return_general_melee_weapon")

	# 临时效果（酒精疲劳回弹）
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	InventoryManager.add_item("F21", 1, {}, false)
	idx = InventoryManager.find_first_slot("F21")
	BodyManager.fatigue = 50.0
	InventoryManager.use_slot(idx)
	_check(is_equal_approx(BodyManager.fatigue, 40.0), "alcohol_fatigue_temp_minus_10", str(BodyManager.fatigue))
	InventoryManager._on_time_advanced(7200.0, false)
	_check(is_equal_approx(BodyManager.fatigue, 55.0), "alcohol_fatigue_rebound_plus_15", str(BodyManager.fatigue))

	# 腐坏（快捷栏中的面包）
	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()
	var qf01: int = InventoryManager.find_first_quickbar_slot("F01")
	var shelf_seconds: float = float(InventoryManager.quickbar[qf01].get("freshness_seconds", 0.0))
	InventoryManager._on_time_advanced(shelf_seconds + 1.0, false)
	_check(float(InventoryManager.quickbar[qf01].get("freshness_seconds", 1.0)) <= 0.0, "food_spoils_after_shelf_life")
	BodyManager.satiety = 40.0
	InventoryManager.use_quickbar(qf01)
	_check(is_equal_approx(BodyManager.satiety, 50.0), "spoiled_food_satiety_10", str(BodyManager.satiety))

	InventoryManager.reset_to_initial()
	BodyManager.reset_to_initial()

# =====================================================================
# 辅助
# =====================================================================

func _first_empty_backpack_slot() -> int:
	for i in range(InventoryManager.get_grid_size()):
		if InventoryManager.get_slot(i).is_empty():
			return i
	return -1

func _set_noon() -> void:
	TimeManager.elapsed_seconds = 12.0 * 3600.0

func _face_player(target: Vector2) -> void:
	if _player == null:
		return
	var angle: float = (target - _player.global_position).angle()
	_player.set("facing_angle", angle)
	if _player.has_method("_update_vision"):
		_player.call("_update_vision")
	if _player.get("facing_indicator") != null:
		_player.get("facing_indicator").rotation = angle
	var cam: Node = _player.get_node_or_null("Camera2D")
	if cam != null:
		cam.call("force_update_scroll")

func _find_pickup(item_id: String) -> Node:
	for node in get_tree().get_nodes_in_group("interactable"):
		if node.get("item_id") != null and String(node.get("item_id")) == item_id and is_instance_valid(node):
			return node
	return null

func _count_pickups() -> int:
	var n := 0
	for node in get_tree().get_nodes_in_group("interactable"):
		if node.get("item_id") != null:
			n += 1
	return n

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

func _check(condition: bool, name: String, detail: String = "") -> void:
	if condition:
		_passes += 1
		print("INV_CHECK PASS ", name, (" " + detail) if detail != "" else "")
	else:
		_failures.append(name + ((" " + detail) if detail != "" else ""))
		print("INV_CHECK FAIL ", name, (" " + detail) if detail != "" else "")

func _frames(count: int) -> void:
	for i in range(count):
		await get_tree().process_frame

func _seconds(seconds: float) -> void:
	await get_tree().create_timer(seconds).timeout

func _shot(file_name: String) -> void:
	if DisplayServer.get_name() == "headless":
		print("INV_CHECK_SHOT_SKIPPED headless ", file_name)
		return
	await RenderingServer.frame_post_draw
	var image: Image = get_viewport().get_texture().get_image()
	if image == null:
		push_error("INV_CHECK_NO_IMAGE " + file_name)
		return
	image.save_png(OUT_DIR + file_name + ".png")
	print("INV_CHECK_SHOT ", file_name)
